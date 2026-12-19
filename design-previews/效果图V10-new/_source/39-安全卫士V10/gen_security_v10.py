# -*- coding: utf-8 -*-
"""安全卫士 V10 新效果图（IMG_5056 / IMG_5058）切图生成：逻辑 614×688 面板。"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from v10_redraw_utils import (ROOT, S, canvas, vgrad, rrect_mask, comp_panel, draw_grad_text,
                              text_on, diamond, radial_glow, diag_wedge, clip_layer, write_asset, FONT, FONT_BOLD)

OUT = os.path.join(ROOT, "assets/V10/25-安全卫士")
PW, PH = 614, 688

GOLD_TXT = [(0.0, (255, 250, 232)), (0.35, (250, 228, 186)), (0.62, (229, 190, 128)), (0.82, (245, 216, 164)), (1.0, (196, 146, 86))]
CREAM_TXT = [(0.0, (255, 246, 228)), (0.55, (239, 219, 185)), (1.0, (209, 180, 136))]


def shadow_rrect(cv, box, radius, blur, color, off=(0, 3)):
    x0, y0, x1, y1 = box
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle(((x0 + off[0]) * S, (y0 + off[1]) * S, (x1 + off[0]) * S, (y1 + off[1]) * S),
                        int(radius * S), fill=color)
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(blur * S)))


def rounded_grad(cv, box, radius, stops, border=None, bw=1.2, inner_hi=True, shadow=True, glow=None):
    x0, y0, x1, y1 = [v for v in box]
    if shadow:
        shadow_rrect(cv, box, radius, 8, (0, 0, 0, 120), (0, 3))
    if glow:
        col, alpha, blur = glow
        lp = Image.new("RGBA", cv.size, (0, 0, 0, 0))
        ImageDraw.Draw(lp).rounded_rectangle((x0 * S, y0 * S, x1 * S, y1 * S), int(radius * S),
                                             outline=col + (alpha,), width=max(1, int(1.8 * S)))
        cv.alpha_composite(lp.filter(ImageFilter.GaussianBlur(blur * S)))
    px0, py0, px1, py1 = int(x0 * S), int(y0 * S), int(x1 * S), int(y1 * S)
    w, h = px1 - px0, py1 - py0
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), fill=255)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(vgrad(w, h, stops), (0, 0), m)
    if inner_hi:
        hi = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(hi).rounded_rectangle((int(1.2 * S), int(1.2 * S), w - int(1.2 * S), int(1.6 * S)),
                                             int(radius * S), outline=(255, 236, 210, 54), width=max(1, int(0.9 * S)))
        layer = Image.alpha_composite(layer, Image.composite(hi, Image.new("RGBA", (w, h), (0, 0, 0, 0)), m))
    if border:
        bm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), outline=255, width=max(1, int(bw * S)))
        bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        bd.paste(vgrad(w, h, border), (0, 0), bm)
        layer = Image.alpha_composite(layer, bd)
    cv.alpha_composite(layer, (px0, py0))


def shield_pts(cx, cy, w, h, inset=0.0):
    """盾牌轮廓（逻辑坐标）。"""
    hw, hh = w / 2 - inset, h / 2 - inset
    return [
        (cx - hw * 0.92, cy - hh * 0.62),
        (cx - hw * 0.55, cy - hh * 0.86),
        (cx - hw * 0.18, cy - hh * 0.72),
        (cx, cy - hh * 0.98),
        (cx + hw * 0.18, cy - hh * 0.72),
        (cx + hw * 0.55, cy - hh * 0.86),
        (cx + hw * 0.92, cy - hh * 0.62),
        (cx + hw * 0.98, cy - hh * 0.05),
        (cx + hw * 0.86, cy + hh * 0.42),
        (cx + hw * 0.50, cy + hh * 0.78),
        (cx, cy + hh * 1.02),
        (cx - hw * 0.50, cy + hh * 0.78),
        (cx - hw * 0.86, cy + hh * 0.42),
        (cx - hw * 0.98, cy - hh * 0.05),
    ]


def draw_small_shield(cv, cx, cy, w, h, check=True):
    """小号绿色认证盾（带白勾、金边）。"""
    pts = [(x * S, y * S) for x, y in shield_pts(cx, cy, w, h)]
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.polygon(pts, fill=(214, 190, 150, 255))
    pts2 = [(x * S, y * S) for x, y in shield_pts(cx, cy + 0.3, w - 2.4, h - 2.4)]
    d.polygon(pts2, fill=(40, 150, 96, 255))
    # 上半高光
    pts3 = [(x * S, y * S) for x, y in shield_pts(cx, cy - h * 0.12, w - 5.5, h * 0.52)]
    d.polygon(pts3, fill=(88, 214, 150, 120))
    if check:
        lw = max(1, int(round(max(1.6, w * 0.10) * S)))
        p = [((cx - w * 0.20) * S, (cy + h * 0.02) * S), ((cx - w * 0.04) * S, (cy + h * 0.17) * S),
             ((cx + w * 0.24) * S, (cy - h * 0.16) * S)]
        d.line(p, fill=(255, 252, 238, 255), width=lw, joint="curve")
    cv.alpha_composite(lay)


def draw_big_shield(cv, cx, cy, w, h):
    # 背后绿光 + 细环
    radial_glow(cv, cx, cy, w * 0.72, h * 0.68, (24, 180, 90), 56)
    ring = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rr = w * 0.52
    rd.ellipse(((cx - rr) * S, (cy - rr) * S, (cx + rr) * S, (cy + rr) * S),
               outline=(214, 188, 142, 70), width=int(1.0 * S))
    cv.alpha_composite(ring.filter(ImageFilter.GaussianBlur(0.6 * S)))
    # 外金属边
    pts = [(x * S, y * S) for x, y in shield_pts(cx, cy, w, h)]
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.polygon(pts, fill=(226, 198, 144, 255))
    d.line(pts + [pts[0]], fill=(250, 232, 186, 255), width=int(1.4 * S), joint="curve")
    cv.alpha_composite(lay)
    # 金属斜切高光
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    p_outer = shield_pts(cx, cy, w, h)
    p_inner = shield_pts(cx, cy + 0.5, w - 5.0, h - 6.0)
    d.line([(x * S, y * S) for x, y in p_outer], fill=(255, 246, 218, 255), width=int(1.8 * S), joint="curve")
    d.line([(x * S, y * S) for x, y in p_inner], fill=(96, 66, 38, 255), width=int(1.6 * S), joint="curve")
    cv.alpha_composite(lay)
    # 内部翡翠绿宝石面：用掩膜贴垂直+斜向渐变
    ip = shield_pts(cx, cy + 0.6, w - 7.0, h - 8.4)
    mask = Image.new("L", cv.size, 0)
    ImageDraw.Draw(mask).polygon([(x * S, y * S) for x, y in ip], fill=255)
    bx0, by0 = int((cx - w * 0.5) * S), int((cy - h * 0.5) * S)
    bx1, by1 = int((cx + w * 0.5) * S), int((cy + h * 0.55) * S)
    bw, bh = bx1 - bx0, by1 - by0
    grad = vgrad(bw, bh, [(0.0, (10, 74, 44)), (0.28, (18, 132, 72)), (0.5, (26, 176, 94)),
                          (0.72, (12, 92, 54)), (1.0, (6, 36, 24))])
    inner = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    inner.paste(grad, (bx0, by0))
    # 斜向晶体切面
    facets = Image.new("RGBA", cv.size, (0, 0, 0, 0)); fd = ImageDraw.Draw(facets)
    fd.polygon([((cx - w * 0.42) * S, (cy - h * 0.2) * S), ((cx - w * 0.06) * S, (cy - h * 0.36) * S),
                ((cx - w * 0.18) * S, (cy + h * 0.3) * S), ((cx - w * 0.36) * S, (cy + h * 0.16) * S)],
               fill=(142, 255, 188, 70))
    fd.polygon([((cx + w * 0.02) * S, (cy - h * 0.36) * S), ((cx + w * 0.4) * S, (cy - h * 0.18) * S),
                ((cx + w * 0.34) * S, (cy + h * 0.16) * S), ((cx + w * 0.06) * S, (cy + h * 0.3) * S)],
               fill=(3, 46, 26, 76))
    fd.polygon([((cx - w * 0.06) * S, (cy - h * 0.34) * S), ((cx + w * 0.02) * S, (cy - h * 0.34) * S),
                ((cx - w * 0.14) * S, (cy + h * 0.34) * S), ((cx - w * 0.22) * S, (cy + h * 0.24) * S)],
               fill=(208, 255, 226, 54))
    inner.alpha_composite(facets)
    inner.putalpha(Image.composite(inner.getchannel("A"), Image.new("L", cv.size, 0), mask))
    # 把原 alpha 与 mask 相乘
    old_a = inner.getchannel("A")
    new_a = Image.fromarray((np.array(old_a, dtype=np.float32) * np.array(mask, dtype=np.float32) / 255.0).astype(np.uint8))
    inner.putalpha(new_a)
    cv.alpha_composite(inner)
    # 宝石内边框高光
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line([(x * S, y * S) for x, y in ip] + [((ip[0][0]) * S, (ip[0][1]) * S)], fill=(255, 246, 214, 130),
           width=int(1.1 * S), joint="curve")
    cv.alpha_composite(lay)
    # 金色大勾（带立体阴影）
    check = [((cx - w * 0.23) * S, (cy + h * 0.02) * S), ((cx - w * 0.04) * S, (cy + h * 0.22) * S),
             ((cx + w * 0.30) * S, (cy - h * 0.24) * S)]
    sh = Image.new("RGBA", cv.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    lw = int(round(max(3.0, w * 0.115) * S))
    sd.line([(x + 1.5 * S, y + 3.0 * S) for x, y in check], fill=(2, 20, 10, 190), width=lw + int(2 * S), joint="curve")
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(1.5 * S)))
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line(check, fill=(108, 76, 38, 255), width=lw + int(2.4 * S), joint="curve")
    d.line(check, fill=(247, 220, 160, 255), width=lw, joint="curve")
    d.line([(x - 0.8 * S, y - 1.0 * S) for x, y in check], fill=(255, 248, 224, 220), width=max(1, int(2.0 * S)), joint="curve")
    cv.alpha_composite(lay)
    # 高光星点
    for (px, py, rr, al) in [(cx - w * 0.30, cy - h * 0.22, 4.2, 200), (cx + w * 0.22, cy - h * 0.36, 3.0, 170),
                             (cx - w * 0.08, cy + h * 0.28, 2.6, 140)]:
        radial_glow(cv, px, py, rr * 2.4, rr * 2.4, (196, 255, 220), al)
        radial_glow(cv, px, py, rr * 0.7, rr * 0.7, (255, 255, 255), 230)


def build_panel_bg():
    cv = canvas(PW, PH)
    # 面板本体
    comp_panel(cv, (0, 0, PW, PH), 26,
               [(0.0, (22, 20, 19)), (0.35, (14, 14, 14)), (0.72, (12, 12, 12)), (1.0, (16, 12, 12))],
               border_stops=[(0.0, (250, 226, 186)), (0.28, (194, 158, 108)), (0.62, (128, 98, 66)),
                             (0.86, (196, 150, 100)), (1.0, (238, 200, 148))],
               bw=1.5, top_hi=False, shadow=True,
               outer_glow=((170, 36, 30), 120, 5))
    # 内层 1px 暗金线
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((4 * S, 4 * S, (PW - 4) * S, (PH - 4) * S), int(22 * S), outline=(224, 192, 146, 34),
                        width=max(1, int(0.8 * S)))
    cv.alpha_composite(lay)
    # 右上角暗红微光 / 右下斜切红楔
    radial_glow(cv, PW * 0.84, 40, 210, 120, (120, 22, 24), 80)
    clip_layer(cv, lambda dr: dr.polygon([((PW - 125) * S, PH * S), (PW * S, (PH - 130) * S),
                                          (PW * S, PH * S)], fill=(112, 18, 24, 108)),
               mask_rrect=(0, 0, PW, PH, 26))
    # 右下斜向流光
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line([((PW - 140) * S, (PH - 10) * S), ((PW - 6) * S, (PH - 120) * S)], fill=(186, 36, 34, 95), width=int(2 * S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(4 * S)))
    # 底部橙红发光条
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line([(PW * 0.22 * S, (PH - 2.2) * S), (PW * 0.64 * S, (PH - 2.2) * S)], fill=(255, 104, 52, 235), width=int(2.4 * S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(2.2 * S)))
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line([(PW * 0.30 * S, (PH - 2.0) * S), (PW * 0.58 * S, (PH - 2.0) * S)], fill=(255, 196, 140, 255), width=int(1.1 * S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.5 * S)))
    return cv



# ===== 从原效果图直接取真实盾牌/图标/标题（1:1 还原） =====
ORIG5056 = os.path.join(ROOT, "design-previews/效果图V10-new/39-安全卫士V10/01-安全卫士-效果图.png")
_PS = 1086.0 / 750.0
_POX, _POY = 97.0, 227.3
_orig_im = Image.open(ORIG5056).convert("RGB")


def _cut_bright(roi, lo=46, hi=150):
    c = np.array(_orig_im.crop(roi)).astype(np.float32)
    a = np.clip((c.max(axis=2) - lo) / (hi - lo), 0, 1)
    bg = np.array([18, 16, 15], np.float32)
    out = np.clip((c - bg * (1 - a[..., None])) / np.maximum(a[..., None], 0.06), 0, 255)
    return Image.fromarray(np.dstack([out, a * 255]).astype(np.uint8), "RGBA")


def _cut_sil(roi, thr=62, feather=0.7):
    c = _orig_im.crop(roi).convert("RGBA"); arr = np.array(c)
    mx = arr[..., :3].max(axis=2)
    m = np.zeros(mx.shape, np.uint8); m[mx > thr] = 255
    mi = Image.fromarray(m, "L").copy(); ImageDraw.floodfill(mi, (0, 0), 128)
    mm = np.array(mi); alpha = np.where(mm == 128, 0, 255).astype(np.uint8)
    # 仅保留从中心连通的主轮廓，清掉裁切边缘的杂光/碎点
    h, w = alpha.shape
    seen = np.zeros((h, w), bool); stack = [(h // 2, w // 2)]
    while stack:
        y, x = stack.pop()
        if y < 0 or x < 0 or y >= h or x >= w or seen[y, x] or alpha[y, x] == 0:
            continue
        seen[y, x] = True
        stack.extend(((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)))
    alpha = alpha * seen.astype(np.uint8)
    arr[..., 3] = np.array(Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(feather)))
    return Image.fromarray(arr, "RGBA")


def _paste_orig(cv, roi, fn, lx=None, ly=None, lw=None, lh=None):
    """按原图像素 ROI 裁出元素，贴到面板局部逻辑坐标 (lx,ly)（不传则按原图映射位置）。"""
    x0, y0, x1, y1 = roi
    if lx is None: lx = (x0 - _POX) / _PS
    if ly is None: ly = (y0 - _POY) / _PS
    if lw is None: lw = (x1 - x0) / _PS
    if lh is None: lh = (y1 - y0) / _PS
    im = fn(roi).resize((max(1, int(round(lw * S))), max(1, int(round(lh * S)))), Image.LANCZOS)
    cv.alpha_composite(im, (int(round(lx * S)), int(round(ly * S))))


def build_main_static():
    cv = canvas(PW, PH)
    # 标题 NG·卫士（原图裁取，保留粗字重与金白渐变/立体投影）
    _paste_orig(cv, (160, 468, 540, 556), _cut_bright)
    # 副标题：红色小盾 + 文案（原图裁取）
    _paste_orig(cv, (158, 584, 210, 637), lambda r: _cut_sil(r, 50, 0.4))
    _paste_orig(cv, (216, 588, 618, 630), _cut_bright)
    # 右侧大盾（原图经典翡翠玻璃+青铜边框盾牌）
    radial_glow(cv, 477, 235, 105, 100, (36, 150, 78), 36)
    _paste_orig(cv, (662, 434, 916, 700), lambda r: _cut_sil(r, 62, 0.7))
    # 2×2 功能卡
    cards = [(32, 342, 298, 411, "作弊工具检测"), (313, 342, 579, 411, "伙牌检测"),
             (32, 431, 298, 499, "禁止数据采集"), (313, 431, 579, 499, "防御数据篡改")]
    for (x0, y0, x1, y1, label) in cards:
        rounded_grad(cv, (x0, y0, x1, y1), 14,
                     [(0.0, (34, 31, 29, 245)), (0.5, (24, 22, 21, 242)), (1.0, (18, 16, 16, 245))],
                     border=[(0.0, (196, 168, 128, 90)), (1.0, (112, 92, 68, 52))], bw=1.0,
                     inner_hi=True, shadow=True)
        _paste_orig(cv, (188, 744, 237, 797), lambda r: _cut_sil(r, 48, 0.4),
                    lx=x0 + 48 - 33.8 / 2, ly=(y0 + y1) / 2 + 0.5 - 36.9 / 2, lw=33.8, lh=36.9)
        text_on(cv, (x0 + 86, (y0 + y1) / 2 + 0.5), label, 23, grad=CREAM_TXT, anchor="lm")
    # 统计卡（数字由 Label 动态写入）
    stats = [(32, 531, 298, 621, "近 30 天封禁人数", "left"), (313, 531, 579, 621, "近 3 天封禁人数", "right")]
    for (x0, y0, x1, y1, label, side) in stats:
        rounded_grad(cv, (x0, y0, x1, y1), 14,
                     [(0.0, (31, 28, 26, 245)), (0.55, (20, 18, 17, 242)), (1.0, (17, 14, 14, 245))],
                     border=[(0.0, (202, 172, 132, 105)), (1.0, (108, 86, 64, 58))], bw=1.0,
                     inner_hi=True, shadow=True)
        gx = x1 - 46 if side == "right" else x0 + 40
        radial_glow(cv, gx, y1 - 14, 90, 46, (150, 26, 28), 92 if side == "right" else 58)
        text_on(cv, ((x0 + x1) / 2, y0 + 26), label, 18, fill=(224, 208, 184, 255), anchor="mm")
    return cv


def build_list_static():
    cv = canvas(PW, PH)
    text_on(cv, (41, 187), "封禁名单", 34, grad=GOLD_TXT, anchor="lm", stroke=0.5,
            stroke_fill=(90, 66, 40, 170), shadow=((0, 2), (0, 0, 0, 130)))
    text_on(cv, (41, 224), "违规账号将获得封禁第 3 天或 30 天", 17, fill=(206, 194, 176, 255), anchor="lm")
    # 实时更新指示
    radial_glow(cv, 466, 187, 14, 14, (255, 66, 56), 130)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse(((466 - 4.5) * S, (187 - 4.5) * S, (466 + 4.5) * S, (187 + 4.5) * S), fill=(255, 84, 72, 255))
    cv.alpha_composite(lay)
    text_on(cv, (585, 188), "名单实时更新", 17, fill=(206, 194, 176, 255), anchor="rm")
    return cv


def build_tabs_bg():
    W, H = 540, 70
    cv = canvas(W, H)
    comp_panel(cv, (0, 0, W, H), 20,
               [(0.0, (30, 26, 25, 235)), (0.45, (24, 20, 20, 230)), (0.72, (44, 18, 20, 232)), (1.0, (34, 14, 16, 235))],
               border_stops=[(0.0, (208, 178, 138, 150)), (0.5, (150, 118, 84, 110)), (1.0, (214, 164, 122, 140))],
               bw=1.1, top_hi=True, shadow=False)
    return cv


def build_tab(text, selected, W=266, H=70):
    cv = canvas(W, H)
    if selected:
        # 选中：黑底、金边、底部红橙发光
        comp_panel(cv, (1, 3, W - 1, H - 5), 16,
                   [(0.0, (18, 16, 16, 250)), (0.55, (9, 8, 8, 252)), (1.0, (10, 7, 8, 252))],
                   border_stops=[(0.0, (252, 230, 190)), (0.5, (190, 152, 104)), (1.0, (236, 190, 140))],
                   bw=1.4, top_hi=True, shadow=False)
        # 底部橙红光带
        lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        d.line([(W * 0.18 * S, (H - 5.5) * S), (W * 0.82 * S, (H - 5.5) * S)], fill=(255, 96, 54, 245), width=int(2.6 * S))
        cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(2.0 * S)))
        lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        d.line([(W * 0.3 * S, (H - 5.2) * S), (W * 0.7 * S, (H - 5.2) * S)], fill=(255, 214, 160, 255), width=int(1.0 * S))
        cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.4 * S)))
        # 底部内红晕
        g = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        gd.ellipse(((W * 0.18) * S, (H - 14) * S, (W * 0.82) * S, (H + 4) * S), fill=(170, 34, 26, 120))
        cv.alpha_composite(g.filter(ImageFilter.GaussianBlur(4 * S)))
        text_on(cv, (W / 2, H / 2 - 2), text, 24, grad=GOLD_TXT, anchor="mm", stroke=0.4,
                stroke_fill=(92, 64, 34, 150))
    else:
        text_on(cv, (W / 2, H / 2 - 2), text, 24, fill=(142, 132, 128, 255), anchor="mm")
    return cv


def build_close():
    W = H = 52
    cv = canvas(W, H)
    radial_glow(cv, 26, 26, 28, 28, (190, 40, 34), 80)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((4 * S, 4 * S, 48 * S, 48 * S), fill=(24, 12, 12, 250))
    cv.alpha_composite(lay)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((4 * S, 4 * S, 48 * S, 48 * S), outline=(238, 198, 150, 255), width=int(1.8 * S))
    d.arc((6.5 * S, 6.5 * S, 45.5 * S, 45.5 * S), 190, 330, fill=(255, 244, 220, 255), width=int(1.2 * S))
    d.line([(18 * S, 18 * S), (34 * S, 34 * S)], fill=(246, 222, 182, 255), width=int(2.2 * S))
    d.line([(34 * S, 18 * S), (18 * S, 34 * S)], fill=(246, 222, 182, 255), width=int(2.2 * S))
    cv.alpha_composite(lay)
    return cv


def build_row_bg():
    W, H = 540, 74
    cv = canvas(W, H)
    rounded_grad(cv, (0, 0, W, H), 14,
                 [(0.0, (30, 27, 26, 242)), (0.5, (20, 18, 18, 240)), (1.0, (16, 13, 13, 242))],
                 border=[(0.0, (196, 166, 128, 100)), (0.5, (126, 102, 78, 64)), (1.0, (188, 136, 104, 86))],
                 bw=1.0, inner_hi=True, shadow=True)
    # 左侧红竖条 + 光晕
    radial_glow(cv, 11, H / 2, 14, 32, (255, 64, 58), 80)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((6 * S, (H / 2 - 26) * S, 11 * S, (H / 2 + 26) * S), int(2.4 * S), fill=(255, 72, 64, 255))
    cv.alpha_composite(lay)
    # 右下角柔和暗红晕
    gl = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    radial_glow(gl, W - 14, H - 6, 115, 34, (150, 26, 28), 72)
    rm = Image.new("L", cv.size, 0)
    ImageDraw.Draw(rm).rounded_rectangle((0, 0, cv.width - 1, cv.height - 1), int(14 * S), fill=255)
    gl.putalpha(Image.composite(gl.getchannel("A"), Image.new("L", cv.size, 0), rm))
    cv.alpha_composite(gl)
    return cv


def build_avatar():
    W = H = 50
    cv = canvas(W, H)
    radial_glow(cv, 25, 25, 24, 24, (190, 150, 96), 60)
    # 圆底
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((3 * S, 3 * S, 47 * S, 47 * S), fill=(42, 40, 38, 255))
    cv.alpha_composite(lay)
    # 内圈暖光
    radial_glow(cv, 25, 22, 18, 18, (110, 98, 84), 90)
    # 人像剪影
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((19.5 * S, 13.5 * S, 30.5 * S, 25 * S), fill=(238, 228, 212, 255))
    d.pieslice((12 * S, 26 * S, 38 * S, 52 * S), 180, 360, fill=(238, 228, 212, 255))
    cv.alpha_composite(lay)
    # 金环
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((3 * S, 3 * S, 47 * S, 47 * S), outline=(232, 198, 146, 255), width=int(2.0 * S))
    d.arc((4.5 * S, 4.5 * S, 45.5 * S, 45.5 * S), 195, 330, fill=(255, 242, 212, 255), width=int(1.2 * S))
    cv.alpha_composite(lay)
    return cv


def build_reason_pill():
    W, H = 110, 30
    cv = canvas(W, H)
    radial_glow(cv, 55, 15, 62, 22, (204, 38, 46), 80)
    comp_panel(cv, (0, 0, W, H), 15,
               [(0.0, (128, 34, 42, 255)), (0.45, (86, 22, 30, 255)), (1.0, (62, 14, 22, 255))],
               border_stops=[(0.0, (255, 122, 112, 235)), (0.55, (206, 58, 62, 210)), (1.0, (255, 112, 100, 210))],
               bw=1.2, top_hi=True, shadow=False)
    return cv


def build_entry_shield():
    W = H = 104
    cv = canvas(W, H)
    # 桌面/HUD 入口盾牌：与面板大盾同款（原图经典翡翠盾+青铜边+金勾），透明底
    radial_glow(cv, 52, 52, 44, 44, (36, 150, 78), 46)
    sh = _cut_sil((662, 434, 916, 700), 62, 0.7)
    # 收紧到真实盾牌轮廓（alpha 包围盒）
    bb = sh.getchannel("A").point(lambda v: 255 if v > 30 else 0).getbbox()
    sh = sh.crop(bb)
    th_h = 96.0
    th_w = th_h * sh.width / sh.height
    im = sh.resize((int(round(th_w * S)), int(round(th_h * S))), Image.LANCZOS)
    cv.alpha_composite(im, (int(round((W - th_w) / 2 * S)), int(round((H - th_h) / 2 * S))))
    return cv


def main():
    ids = {}
    write_asset(OUT, "sg_panel_bg", build_panel_bg())
    write_asset(OUT, "sg_main_static", build_main_static())
    write_asset(OUT, "sg_list_static", build_list_static())
    write_asset(OUT, "sg_tabs_bg", build_tabs_bg())
    write_asset(OUT, "sg_tab0_on", build_tab("安全卫士", True))
    write_asset(OUT, "sg_tab0_off", build_tab("安全卫士", False))
    write_asset(OUT, "sg_tab1_on", build_tab("封禁名单", True))
    write_asset(OUT, "sg_tab1_off", build_tab("封禁名单", False))
    write_asset(OUT, "sg_close", build_close())
    write_asset(OUT, "sg_row_bg", build_row_bg())
    write_asset(OUT, "sg_avatar", build_avatar())
    write_asset(OUT, "sg_reason_pill", build_reason_pill())
    write_asset(OUT, "sg_entry_shield", build_entry_shield())


if __name__ == "__main__":
    main()
