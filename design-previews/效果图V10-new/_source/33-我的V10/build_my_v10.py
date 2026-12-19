# -*- coding: utf-8 -*-
"""「我的」V10 黑红 NG 风格效果图生成器（只输出效果图，不改游戏资源）。"""
import os, sys, math
import numpy as np
from PIL import Image, ImageFont, ImageDraw
import cv2

ROOT = "/Volumes/SSD/qing"
sys.path.insert(0, os.path.join(ROOT, "design-previews/效果图V10-new/_source/32-系统设置"))
import build_settings_v10 as st

FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
MY_A = os.path.join(ROOT, "assets/V10/04-我的")
CUR = "/tmp/my_cur.png"   # 用户当前实机截图裁切 750x1624
OUTDIR = os.path.join(ROOT, "design-previews/效果图V10-new/33-我的V10")
LOG = 2
W, H = 750 * LOG, 1624 * LOG

# palette
GOLD_STOPS = [(0.0, (244, 233, 218)), (0.30, (230, 214, 194)), (0.68, (208, 187, 162)), (1.0, (178, 154, 127))]
WARM_TXT = [(0.0, (208, 200, 187)), (1.0, (172, 162, 148))]
DIM_TXT = [(0.0, (174, 167, 157)), (1.0, (146, 138, 128))]


def P(v):
    return int(round(v * LOG))


def over_rgb(sub, rgb, a):
    a = a[..., None]
    sub[:] = sub * (1 - a) + rgb * a


def over_flat(sub, color, a):
    over_rgb(sub, np.array(color, np.float32)[None, None, :], a)


def sdf_local(Wl, Hl, r):
    y, x = np.mgrid[0:Hl, 0:Wl].astype(np.float32) + 0.5
    qx = np.abs(x - Wl / 2) - (Wl / 2 - r)
    qy = np.abs(y - Hl / 2) - (Hl / 2 - r)
    d = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - r
    return d, x, y


def sdf_rect(x, y, Wl, Hl, r):
    qx = np.abs(x - Wl / 2) - (Wl / 2 - r)
    qy = np.abs(y - Hl / 2) - (Hl / 2 - r)
    return np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - r


def grad_rgb(Hl, Wl, stops):
    ys = np.linspace(0, 1, Hl, dtype=np.float32)
    out = np.zeros((Hl, Wl, 3), np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(ys, [s[0] for s in stops], [s[1][ch] for s in stops])[:, None]
    return out


# ---------------- text ----------------
def draw_text(base, txt, x, y, size, stops=None, color=(210, 200, 186), tracking=0.8,
              stroke=0.5, anchor="center", shadow=0.45, shadow_blur=2.2, shadow_dy=1.2, dy=0.0):
    """font size in logical px; placement center/left/right-center at logical (x,y)."""
    fp = int(round(size * LOG))
    m = st.text_mask(txt, fp, stroke, tracking)
    ih, iw = m.shape
    if anchor == "center":
        x0 = int(round(x * LOG - iw / 2)); y0 = int(round(y * LOG - ih / 2 + dy * LOG))
    elif anchor == "left":
        x0 = int(round(x * LOG)); y0 = int(round(y * LOG - ih / 2 + dy * LOG))
    elif anchor == "right":
        x0 = int(round(x * LOG - iw)); y0 = int(round(y * LOG - ih / 2 + dy * LOG))
    else:
        raise ValueError(anchor)
    # shadow
    if shadow > 0:
        pad = 12
        sm = np.zeros((H + pad * 2, W + pad * 2), np.float32)
        sy = y0 + pad + int(round(shadow_dy * LOG)); sx = x0 + pad
        sm[sy:sy + ih, sx:sx + iw] = m
        sm = cv2.GaussianBlur(sm, (0, 0), shadow_blur * LOG)[pad:pad + H, pad:pad + W] * shadow
        base[:] = base * (1 - sm[..., None] * 0.85)
    # clip to canvas
    x0c, x1c = max(0, x0), min(W, x0 + iw)
    y0c, y1c = max(0, y0), min(H, y0 + ih)
    if x0c >= x1c or y0c >= y1c:
        return
    mm = m[y0c - y0:y1c - y0, x0c - x0:x1c - x0]
    if stops is not None:
        fill = np.zeros((ih, iw, 3), np.float32)
        v = np.linspace(0, 1, ih, dtype=np.float32)
        for ch in range(3):
            fill[..., ch] = np.interp(v, [s[0] for s in stops], [s[1][ch] for s in stops])[:, None]
        fill = fill[y0c - y0:y1c - y0, x0c - x0:x1c - x0]
    else:
        fill = np.array(color, np.float32)[None, None, :]
    region = base[y0c:y1c, x0c:x1c]
    region[:] = region * (1 - mm[..., None]) + fill * mm[..., None]


# ---------------- glass card ----------------
CARD_STOPS = [(0.0, (56, 53, 52)), (0.06, (44, 42, 41)), (0.18, (35, 34, 33)),
              (0.42, (25, 24, 24)), (0.72, (17, 17, 17)), (1.0, (11, 11, 11))]


def draw_glass_card(base, X, Y, Wl, Hl, R, top_boost=0.0, red_bottom=1.0, border_w=1.35, shadow=True):
    """logical coordinates."""
    x0, y0 = P(X), P(Y)
    w, h = P(Wl), P(Hl)
    m = P(30)
    px0, py0 = x0 - m, y0 - m
    pw, ph = w + m * 2, h + m * 2
    sub = base[py0:py0 + ph, px0:px0 + pw].copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32) + 0.5
    gx, gy = xx, yy
    # card local coords (0..w, 0..h)
    lx, ly = gx - m, gy - m
    d = sdf_rect(lx, ly, w, h, R * LOG)
    inside = np.clip(0.5 - d, 0, 1)
    # outer shadow
    if shadow:
        sh = np.zeros((ph, pw), np.float32)
        dx, dy = 0, int(round(7 * LOG))
        sh[dy:, :] = inside[:ph - dy, :]
        sh = cv2.GaussianBlur(sh, (0, 0), 11 * LOG) * 0.62
        sub *= (1 - sh[..., None])
        # ambient dark red behind bottom edge
        g0 = np.exp(-(((lx - w * 0.5) / (w * 0.42)) ** 2 + ((ly - h) / (38 * LOG)) ** 2))
        sub += g0[..., None] * np.array([9 * red_bottom, 1.8 * red_bottom, 1.6 * red_bottom], np.float32)
    # fill
    t = np.clip(ly / h, 0, 1)
    stops = CARD_STOPS
    fill = np.zeros((ph, pw, 3), np.float32)
    for ch in range(3):
        fill[..., ch] = np.interp(t, [s[0] for s in stops], [s[1][ch] for s in stops])
    fill += top_boost
    # top sheen
    g = np.exp(-(((lx - w * 0.5) / (w * 0.44)) ** 2 + ((ly - 6 * LOG) / (54 * LOG)) ** 2))
    fill += g[..., None] * np.array([20, 19, 18], np.float32)
    # upper-left diagonal soft gloss
    gd = np.exp(-(((lx - w * 0.16) / (w * 0.34)) ** 2 + ((ly - 44 * LOG) / (76 * LOG)) ** 2))
    fill += gd[..., None] * np.array([8, 8, 7], np.float32)
    # bottom red glow (dark wine, restrained but clearly present like settings rows)
    gb = np.exp(-(((lx - w * 0.50) / (w * 0.34)) ** 2 + ((ly - h) / (48 * LOG)) ** 2))
    fill += gb[..., None] * np.array([27 * red_bottom, 6.0 * red_bottom, 5.2 * red_bottom], np.float32)
    gb2 = np.exp(-(((lx - w * 0.82) / (w * 0.28)) ** 2 + ((ly - h * 1.02) / (44 * LOG)) ** 2))
    fill += gb2[..., None] * np.array([32 * red_bottom, 6.8 * red_bottom, 5.8 * red_bottom], np.float32)
    gb3 = np.exp(-(((lx - w * 0.98) / (w * 0.16)) ** 2 + ((ly - h * 0.80) / (h * 0.30)) ** 2))
    fill += gb3[..., None] * np.array([22 * red_bottom, 4.6 * red_bottom, 4.0 * red_bottom], np.float32)
    # fine grain
    rng = np.random.default_rng(int(X * 3 + Y))
    fill += rng.normal(0, 1.0, (ph, pw, 1)).astype(np.float32)
    fill = np.clip(fill, 0, 255)
    # composite fill onto sub
    sub = sub * (1 - inside[..., None]) + fill * inside[..., None]
    # inner subtle glow near top border
    in_top = np.exp(-(((ly - 4 * LOG) / (5 * LOG)) ** 2)) * np.exp(-(((lx - w * 0.5) / (w * 0.40)) ** 2))
    sub += (in_top * inside)[..., None] * np.array([9, 8, 7], np.float32)
    # border band
    bw = border_w * LOG
    inner = np.clip(0.5 - (d + bw), 0, 1)
    band = np.clip(inside - inner, 0, 1)
    bt = np.clip(ly / h, 0, 1)
    bstops = [(0.0, (152, 128, 114)), (0.24, (114, 86, 80)), (0.50, (98, 58, 57)),
              (0.74, (128, 54, 52)), (1.0, (174, 68, 63))]
    bc = np.zeros((ph, pw, 3), np.float32)
    for ch in range(3):
        bc[..., ch] = np.interp(bt, [s[0] for s in bstops], [s[1][ch] for s in bstops])
    # top center brighter hairline
    xt = np.exp(-(((lx - w * 0.5) / (w * 0.34)) ** 2)) * np.exp(-((ly) / (4 * LOG)) ** 2)
    bc += xt[..., None] * np.array([46, 42, 36], np.float32)
    # bottom center red edge localized
    xb = np.exp(-(((lx - w * 0.5) / (w * 0.26)) ** 2)) * np.exp(-((ly - h) / (6 * LOG)) ** 2)
    bc = bc * (1 - 0.50 * xb[..., None]) + np.array([228, 112, 96], np.float32)[None, None, :] * (0.50 * xb[..., None]) * red_bottom
    # lower-right red border wash (echo settings rows)
    xr = (np.clip((lx / w - 0.52) / 0.48, 0, 1) ** 1.2) * (np.clip((ly / h - 0.35) / 0.65, 0, 1) ** 1.2)
    bc = bc * (1 - 0.34 * xr[..., None]) + np.array([176, 62, 57], np.float32)[None, None, :] * (0.34 * xr[..., None]) * red_bottom
    sub = sub * (1 - band[..., None]) + np.clip(bc, 0, 255) * band[..., None]
    # inner top highlight line (cream, subtle)
    dhl = np.abs(d + bw + 1.4 * LOG)
    hl = np.exp(-(dhl / (0.8 * LOG)) ** 2) * np.exp(-(((lx - w * 0.5) / (w * 0.38)) ** 2)) * 0.10
    sub = sub * (1 - hl[..., None]) + np.array([216, 198, 172], np.float32)[None, None, :] * hl[..., None]
    base[py0:py0 + ph, px0:px0 + pw] = np.clip(sub, 0, 255)


# ---------------- background ----------------
def build_bg():
    rgb = st.vgrad(H, W, [(0.0, (15, 15, 16)), (0.10, (13, 13, 14)), (0.30, (11, 11, 12)),
                          (0.55, (8, 8, 9)), (0.76, (9, 9, 10)), (1.0, (12, 12, 13))])
    d, x, y = st.sdf_round_rect(W, H, 1)
    cx, cy = W * 0.5, H * 0.34
    g = np.exp(-(((x - cx) / (W * 0.44)) ** 2 + ((y - cy) / (H * 0.26)) ** 2))
    rgb += g[..., None] * np.array([4.6, 4.4, 4.6], np.float32)
    # top-right ribbons
    top_curves = [
        ((292, 150), (470, 118), (628, 56), (777, -12)),
        ((420, 112), (552, 80), (668, 28), (777, -18)),
        ((585, 96), (656, 66), (718, 32), (768, 6)),
    ]
    for i, c in enumerate(top_curves):
        rgb = st.add_wave(rgb, W, H, c, 0.56 if i == 2 else (0.74 if i == 1 else 1.38))
    # bottom ribbons (visible between functions panel and bar)
    bot_curves = [
        ((-40, 1512), (230, 1538), (450, 1448), (790, 1366)),
        ((-20, 1562), (260, 1582), (498, 1436), (790, 1322)),
        ((160, 1550), (380, 1520), (596, 1446), (800, 1380)),
        ((-30, 1452), (190, 1488), (420, 1440), (760, 1358)),
    ]
    for i, c in enumerate(bot_curves):
        rgb = st.add_wave(rgb, W, H, c, 1.02 if i == 0 else (0.92 if i == 1 else (0.52 if i == 2 else 0.40)))
    # soft ambient red at wave crossings
    for (wx, wy, rx, ry, amp) in [(668, 34, 160, 92, 20), (540, 1452, 190, 118, 13), (330, 1490, 86, 40, 15), (720, 760, 120, 260, 7)]:
        gg = np.exp(-(((x - wx * LOG) / (rx * LOG)) ** 2 + ((y - wy * LOG) / (ry * LOG)) ** 2))
        rgb += gg[..., None] * np.array([amp, amp * 0.14, amp * 0.12], np.float32)
    # gentle side vignette + film grain
    vx = np.abs(x / W - 0.5) * 2
    vy = np.abs(y / H - 0.5) * 2
    vig = np.clip((vx ** 2.4 + vy ** 2.6) * 0.5, 0, 1)
    rgb *= (1.0 - 0.30 * vig)[..., None]
    rng = np.random.default_rng(11)
    rgb += rng.normal(0, 1.05, (H, W, 1)).astype(np.float32)
    # subtle dust particles
    for (px_, py_, rr, a_, col) in [
        (612, 288, 1.1, 40, (214, 186, 150)), (668, 398, 0.8, 30, (214, 186, 150)),
        (92, 548, 0.9, 26, (214, 186, 150)), (686, 650, 1.0, 26, (200, 140, 120)),
        (64, 786, 0.8, 26, (208, 176, 140)), (700, 884, 0.9, 22, (190, 120, 105)),
        (70, 1010, 0.7, 24, (208, 176, 140)), (676, 1112, 0.8, 22, (190, 120, 105)),
        (120, 1280, 1.0, 28, (204, 172, 136)), (612, 1318, 0.9, 34, (204, 172, 136)),
        (184, 1354, 0.7, 22, (190, 128, 110)), (558, 1256, 0.8, 22, (196, 134, 116)),
    ]:
        gx, gy = px_ * LOG, py_ * LOG
        rr2 = (rr * 2.6 * LOG) ** 2
        yy0, yy1 = int(max(0, gy - rr * 8 * LOG)), int(min(H, gy + rr * 8 * LOG))
        xx0, xx1 = int(max(0, gx - rr * 8 * LOG)), int(min(W, gx + rr * 8 * LOG))
        if yy1 <= yy0 or xx1 <= xx0: continue
        yy_, xx_ = np.mgrid[yy0:yy1, xx0:xx1].astype(np.float32)
        aa = np.exp(-(((xx_ - gx) ** 2 + (yy_ - gy) ** 2) / rr2)) * (a_ / 255.0)
        rgb[yy0:yy1, xx0:xx1] += aa[..., None] * np.array(col, np.float32)
    return np.clip(rgb, 0, 255)


# ---------------- glyph extraction ----------------
_glyph_cache = {}


def glyph_mask(name, max_w, max_h):
    """Extract bright glyph from old circular icon, recolor as mask. Returns float alpha at 2x."""
    im = Image.open(os.path.join(MY_A, name + ".png")).convert("RGBA")
    a = np.asarray(im).astype(np.float32)
    hh = a.shape[0]; c = hh / 2.0
    yy, xx = np.mgrid[0:hh, 0:hh].astype(np.float32)
    rr = np.sqrt((xx - c + 0.5) ** 2 + (yy - c + 0.5) ** 2)
    rmax = 70 if hh == 248 else 48
    lum = a[..., :3].mean(2)
    alpha = a[..., 3] / 255.0
    m = np.clip((lum - 96) / (146 - 96), 0, 1) * alpha * (rr < rmax)
    ys, xs = np.where(m > 0.08)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    mc = m[y0:y1, x0:x1]
    # crop tight on >0.15 for consistent scale
    ys, xs = np.where(mc > 0.14)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    mc = mc[y0:y1, x0:x1]
    tw = max(1, int(round(max_w * LOG))); th = max(1, int(round(max_h * LOG)))
    sc = min(tw / mc.shape[1], th / mc.shape[0])
    nw, nh = max(1, int(round(mc.shape[1] * sc))), max(1, int(round(mc.shape[0] * sc)))
    mm = cv2.resize(mc, (nw, nh), interpolation=cv2.INTER_AREA if sc < 1 else cv2.INTER_CUBIC)
    mm = np.clip(mm, 0, 1)
    return mm


def draw_glyph(base, name, cx, cy, max_w, max_h, stops=None, shadow=True, shadow_a=0.55):
    if stops is None:
        stops = [(0.0, (236, 220, 192)), (0.45, (212, 188, 152)), (1.0, (166, 138, 106))]
    mm = glyph_mask(name, max_w, max_h)
    gh, gw = mm.shape
    x0 = int(round(cx * LOG - gw / 2)); y0 = int(round(cy * LOG - gh / 2))
    if shadow:
        pad = 18
        sm = np.zeros((H + pad * 2, W + pad * 2), np.float32)
        sy = y0 + pad + int(round(1.6 * LOG)); sx = x0 + pad
        sm[sy:sy + gh, sx:sx + gw] = mm
        sm = cv2.GaussianBlur(sm, (0, 0), 2.0 * LOG)[pad:pad + H, pad:pad + W] * shadow_a
        base[:] = base * (1 - sm[..., None] * 0.9)
    x0c, x1c = max(0, x0), min(W, x0 + gw)
    y0c, y1c = max(0, y0), min(H, y0 + gh)
    if x0c >= x1c or y0c >= y1c: return
    mmc = mm[y0c - y0:y1c - y0, x0c - x0:x1c - x0]
    fill = np.zeros((gh, gw, 3), np.float32)
    v = np.linspace(0, 1, gh, dtype=np.float32)
    for ch in range(3):
        fill[..., ch] = np.interp(v, [s[0] for s in stops], [s[1][ch] for s in stops])[:, None]
    fill = fill[y0c - y0:y1c - y0, x0c - x0:x1c - x0]
    region = base[y0c:y1c, x0c:x1c]
    region[:] = region * (1 - mmc[..., None]) + fill * mmc[..., None]


# ---------------- avatar ----------------
def avatar_photo(size_px):
    """Crop inner avatar from current screenshot, circular."""
    cur = Image.open(CUR).convert("RGBA")
    # inner circle center (~112,101), take r=48 to avoid old ring
    cx, cy, r = 112, 101, 48
    crop = cur.crop((cx - r, cy - r, cx + r, cy + r)).resize((size_px, size_px), Image.LANCZOS)
    arr = np.asarray(crop).astype(np.float32)
    yy, xx = np.mgrid[0:size_px, 0:size_px].astype(np.float32)
    c = (size_px - 1) / 2.0
    rr = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
    rad = size_px / 2.0
    mask = np.clip((rad - rr) / 1.4, 0, 1)
    return arr[..., :3], mask


def draw_avatar(base, cx, cy, r_out, r_photo):
    """new champagne/wine glass ring + real avatar photo."""
    # photo
    sz = int(round((r_photo + 1) * 2 * LOG))
    prgb, pmask = avatar_photo(sz)
    px0 = int(round(cx * LOG - sz / 2)); py0 = int(round(cy * LOG - sz / 2))
    # soft shadow under ring
    rad = r_out * LOG
    pad = int(round(rad + 22 * LOG))
    lx0, ly0 = int(round(cx * LOG)) - pad, int(round(cy * LOG)) - pad
    s = pad * 2
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    gx, gy = xx + lx0, yy + ly0
    rr = np.sqrt((gx - cx * LOG) ** 2 + (gy - cy * LOG) ** 2)
    sub = base[ly0:ly0 + s, lx0:lx0 + s].copy()
    # outer dark red halo
    halo = np.exp(-((rr - rad) / (6.5 * LOG)) ** 2) * 0.22
    sub += halo[..., None] * np.array([130, 22, 20], np.float32) * 0.45
    # outer shadow
    sh = np.exp(-((np.maximum(rr - rad, 0)) / (5.0 * LOG)) ** 2) * (rr >= rad) * 0.55
    sub *= (1 - sh[..., None])
    base[ly0:ly0 + s, lx0:lx0 + s] = np.clip(sub, 0, 255)
    # photo (clip circle)
    x0c, x1c = max(0, px0), min(W, px0 + sz)
    y0c, y1c = max(0, py0), min(H, py0 + sz)
    region = base[y0c:y1c, x0c:x1c]
    mm = pmask[y0c - py0:y1c - py0, x0c - px0:x1c - px0]
    rgb = prgb[y0c - py0:y1c - py0, x0c - px0:x1c - px0]
    region[:] = region * (1 - mm[..., None]) + rgb * mm[..., None]
    # rings
    def ring(radius, thick, stops_top_bottom, alpha=1.0, boost_bottom_red=0.0):
        nonlocal base
        r0 = radius * LOG
        th = thick * LOG
        d = np.abs(rr - r0) - th / 2 - 0.45
        ma = np.clip(0.5 - d, 0, 1) * alpha
        # local vertical color gradient top->bottom
        t = np.clip((gy - (cy * LOG - r0)) / (2 * r0), 0, 1)
        col = np.zeros((s, s, 3), np.float32)
        for ch in range(3):
            col[..., ch] = np.interp(t, [p[0] for p in stops_top_bottom], [p[1][ch] for p in stops_top_bottom])
        if boost_bottom_red > 0:
            wb = np.clip((t - 0.55) / 0.45, 0, 1) ** 1.4 * boost_bottom_red
            col = col * (1 - wb[..., None]) + np.array([168, 56, 50], np.float32)[None, None, :] * wb[..., None]
        # specular top-left arc
        ang = np.arctan2(gy - cy * LOG, gx - cx * LOG)
        spec = np.exp(-((ang + 2.25) / 0.55) ** 2) * ma * 0.7
        sub2 = base[ly0:ly0 + s, lx0:lx0 + s]
        sub2[:] = sub2 * (1 - ma[..., None]) + np.clip(col, 0, 255) * ma[..., None]
        sub2[:] = sub2 * (1 - spec[..., None]) + np.array([250, 236, 210], np.float32)[None, None, :] * spec[..., None]
    # dark gap ring first
    ring(r_out + 0.2, 1.6, [(0, (22, 18, 18)), (1, (14, 10, 10))], 0.9)
    # outer champagne/wine ring
    ring(r_out, 2.2, [(0.0, (206, 180, 140)), (0.35, (158, 128, 98)), (0.72, (112, 70, 62)), (1.0, (160, 62, 54))], 1.0, 0.25)
    # inner thin champagne ring
    ring(r_photo + 1.2, 0.85, [(0.0, (224, 202, 166)), (0.5, (158, 132, 102)), (1.0, (128, 86, 72))], 0.75)


# ---------------- icon disc ----------------
def draw_icon(base, cx, cy, glyph_name, gw, gh, label):
    R = 51.5  # disc radius logical
    pad = 20
    x0 = int(round((cx - R - pad) * LOG)); y0 = int(round((cy - R - pad) * LOG))
    s = int(round((R + pad) * 2 * LOG))
    sub = base[y0:y0 + s, x0:x0 + s].copy()
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32) + 0.5
    gx = xx + x0; gy = yy + y0
    ccx, ccy = cx * LOG, cy * LOG
    rr = np.sqrt((gx - ccx) ** 2 + (gy - ccy) ** 2)
    rad = R * LOG
    win = np.clip((rad + (pad - 5) * LOG - rr) / (7 * LOG), 0, 1)
    # drop shadow
    sh = np.exp(-((np.maximum(rr - rad + 1 * LOG, 0)) / (6.5 * LOG)) ** 2) * (rr > rad - 1) * 0.62
    # offset downward shadow
    gy_sh = gy - 3.0 * LOG
    rr_sh = np.sqrt((gx - ccx) ** 2 + (gy_sh - ccy) ** 2)
    sh = np.exp(-((np.maximum(rr_sh - rad, 0)) / (6.0 * LOG)) ** 2) * (rr_sh > rad) * 0.6
    sh *= win
    sub *= (1 - sh[..., None])
    # subtle dark red ambient lower-right (consistent across all icons)
    ang_g = (gx - ccx - 0.55 * rad) ** 2 + (gy - ccy - 0.62 * rad) ** 2
    g_red = np.exp(-ang_g / ((0.95 * rad) ** 2)) * 0.32
    # fade ambient out before patch boundary so no square edge shows
    g_red = g_red * win
    sub += g_red[..., None] * np.array([136, 22, 19], np.float32) * 0.62
    # disc fill
    d = rr - rad
    inside = np.clip(0.5 - d, 0, 1)
    ty = np.clip((gy - (ccy - rad)) / (2 * rad), 0, 1)
    stops = [(0.0, (46, 44, 43)), (0.18, (36, 34, 34)), (0.50, (24, 23, 23)), (0.80, (16, 16, 16)), (1.0, (10, 10, 11))]
    fill = np.zeros((s, s, 3), np.float32)
    for ch in range(3):
        fill[..., ch] = np.interp(ty, [p[0] for p in stops], [p[1][ch] for p in stops])
    # top-left sheen
    gl = np.exp(-((((gx - ccx + 0.35 * rad) / (0.85 * rad)) ** 2) + (((gy - ccy + 0.55 * rad) / (0.62 * rad)) ** 2)))
    fill += gl[..., None] * np.array([14, 13, 12], np.float32)
    # consistent subtle dark red inner glow lower-right
    gr = np.exp(-((((gx - ccx - 0.42 * rad) / (0.78 * rad)) ** 2) + (((gy - ccy - 0.50 * rad) / (0.72 * rad)) ** 2)))
    fill += gr[..., None] * np.array([50, 9, 7.5], np.float32)
    # inner bottom edge dark vignette
    fill *= (1 - np.clip((ty - 0.72) / 0.28, 0, 1)[..., None] * 0.25)
    rng = np.random.default_rng(int(cx * 7 + cy))
    fill += rng.normal(0, 0.9, (s, s, 1)).astype(np.float32)
    fill = np.clip(fill, 0, 255)
    sub = sub * (1 - inside[..., None]) + fill * inside[..., None]
    # outer border ring r= R (1.3 logical)
    bw = 1.25 * LOG
    inner = np.clip(0.5 - (rr - rad + bw), 0, 1)
    band = np.clip(inside - inner, 0, 1)
    t = ty
    bstops = [(0.0, (184, 158, 124)), (0.28, (134, 108, 84)), (0.58, (98, 68, 60)), (0.80, (138, 52, 49)), (1.0, (176, 58, 53))]
    bc = np.zeros((s, s, 3), np.float32)
    for ch in range(3):
        bc[..., ch] = np.interp(t, [p[0] for p in bstops], [p[1][ch] for p in bstops])
    # top-left specular arc on border
    ang = np.arctan2(gy - ccy, gx - ccx)
    spec = np.exp(-((ang + 2.25) / 0.6) ** 2) * band * 0.55
    sub = sub * (1 - band[..., None]) + np.clip(bc, 0, 255) * band[..., None]
    sub = sub * (1 - spec[..., None]) + np.array([244, 228, 200], np.float32)[None, None, :] * spec[..., None]
    # inner hairline ring for layering
    r_in = rad - 5.2 * LOG
    hline = np.exp(-((np.abs(rr - r_in) - 0.4) / (0.65 * LOG)) ** 2) * 0.10
    sub = sub * (1 - hline[..., None]) + np.array([210, 190, 160], np.float32)[None, None, :] * hline[..., None]
    base[y0:y0 + s, x0:x0 + s] = np.clip(sub, 0, 255)
    # glyph
    draw_glyph(base, glyph_name, cx, cy - 0.5, gw, gh)
    # label
    draw_text(base, label, cx, cy + 89, 23, stops=WARM_TXT, tracking=0.5, shadow=0.5)


# ---------------- components ----------------
def draw_profile_card(base):
    draw_glass_card(base, 47, 32, 656, 254, 24, top_boost=1.0, red_bottom=1.0)
    # top center wine diamond accent
    cx, cy = 375, 32.5
    pts = np.array([[cx, cy - 5.2], [cx + 4.6, cy], [cx, cy + 5.2], [cx - 4.6, cy]], np.int32) * LOG
    mask = np.zeros((H, W), np.uint8)
    cv2.fillConvexPoly(mask, pts, 255, cv2.LINE_AA)
    ma = mask.astype(np.float32) / 255.0
    # subtle glow
    gl = cv2.GaussianBlur(ma, (0, 0), 4 * LOG) * 0.45
    base += gl[..., None] * np.array([140, 28, 24], np.float32) * 0.5
    base[:] = base * (1 - ma[..., None]) + np.array([156, 40, 37], np.float32)[None, None, :] * ma[..., None]
    # highlight edge top-left
    hl = np.clip(ma - np.roll(np.roll(ma, 1, 0), 1, 1), 0, 1) * 0.4
    base += hl[..., None] * np.array([110, 70, 52], np.float32)
    # avatar + ring
    draw_avatar(base, 113, 102, 56.5, 50.2)
    # role badge
    draw_badge(base, 67, 176, 92, 28, "群主")
    # name / id
    draw_text(base, "a1", 202, 88, 41, stops=GOLD_STOPS, anchor="left", tracking=0.6, shadow=0.5)
    draw_text(base, "ID 856233", 202, 131, 20, stops=[(0,(186,179,168)),(1,(152,145,135))], anchor="left", tracking=0.7, shadow=0.4)
    # currency pills
    draw_pill(base, 460, 50, 230, 48, "coin", "49561", "金币")
    draw_pill(base, 460, 110, 230, 48, "diamond", "3090", "钻石")
    # stats divider + stats
    ydiv = 216
    x0, x1 = P(76), P(674)
    yy = np.arange(P(ydiv) - 3, P(ydiv) + 4).astype(np.float32)
    prof = np.exp(-((yy - P(ydiv)) / 1.0) ** 2)
    xx = np.linspace(0, 1, x1 - x0, dtype=np.float32)
    fade = np.clip(np.sin(xx * np.pi), 0, 1) ** 0.7 * 0.22
    reg = base[P(ydiv) - 3:P(ydiv) + 4, x0:x1]
    la = prof[:, None] * fade[None, :]
    reg[:] = reg * (1 - la[..., None]) + np.array([190, 166, 134], np.float32)[None, None, :] * la[..., None]
    # vertical dividers
    for xd in [184.5, 311.0, 437.5, 563.5]:
        xa = P(xd) - 3; xb = P(xd) + 4
        yya, yyb = P(229), P(280)
        xx_ = np.arange(xa, xb).astype(np.float32)
        prof_ = np.exp(-((xx_ - P(xd)) / 1.0) ** 2)
        yy_ = np.linspace(0, 1, yyb - yya, dtype=np.float32)
        fade_ = np.clip(np.sin(yy_ * np.pi), 0, 1) ** 0.6 * 0.22
        reg = base[yya:yyb, xa:xb]
        la = prof_[None, :] * fade_[:, None]
        reg[:] = reg * (1 - la[..., None]) + np.array([182, 158, 128], np.float32)[None, None, :] * la[..., None]
    stats = [("总手数", "0", 123), ("总胜率", "0.00%", 248), ("胜局", "0", 375), ("平局", "0", 500), ("负局", "0", 626)]
    for lab, val, cx in stats:
        draw_text(base, lab, cx, 242, 17.5, stops=DIM_TXT, tracking=0.5, shadow=0.35)
        draw_text(base, val, cx, 267, 26, stops=GOLD_STOPS, tracking=0.6, shadow=0.45)


def draw_badge(base, X, Y, Wl, Hl, txt):
    """dark wine glass pill badge."""
    x0, y0 = P(X), P(Y); w, h = P(Wl), P(Hl); r = h / 2
    pad = P(14)
    px, py = x0 - pad, y0 - pad
    s = w + pad * 2; t = h + pad * 2
    yy, xx = np.mgrid[0:t, 0:s].astype(np.float32) + 0.5
    gx, gy = xx - pad, yy - pad
    d = sdf_rect(gx, gy, w, h, r)
    inside = np.clip(0.5 - d, 0, 1)
    # glow under
    gl = np.exp(-((np.maximum(np.abs(gx - s/2) - w/2, 0)) / (8*LOG)) ** 2) * 0.35
    sub = base[py:py + t, px:px + s].copy()
    # shadow
    sh = np.zeros((t, s), np.float32)
    dy = int(round(2.5 * LOG)); sh[dy:, :] = inside[:t - dy, :]
    sh = cv2.GaussianBlur(sh, (0, 0), 4 * LOG) * 0.45
    sub *= (1 - sh[..., None])
    ty = np.clip(gy / h, 0, 1)
    fill = np.zeros((t, s, 3), np.float32)
    fstops = [(0.0, (118, 38, 37)), (0.45, (84, 27, 28)), (1.0, (46, 16, 17))]
    for ch in range(3):
        fill[..., ch] = np.interp(ty, [p[0] for p in fstops], [p[1][ch] for p in fstops])
    # top sheen
    gs = np.exp(-(((gx - w/2) / (w * 0.45)) ** 2 + ((gy) / (h * 0.5)) ** 2))
    fill += gs[..., None] * np.array([18, 10, 8], np.float32)
    sub = sub * (1 - inside[..., None]) + fill * inside[..., None]
    bw = 1.0 * LOG
    inner = np.clip(0.5 - (d + bw), 0, 1)
    band = np.clip(inside - inner, 0, 1)
    bc = np.zeros((t, s, 3), np.float32)
    bstops = [(0.0, (188, 120, 88)), (0.5, (152, 74, 63)), (1.0, (152, 58, 52))]
    for ch in range(3):
        bc[..., ch] = np.interp(ty, [p[0] for p in bstops], [p[1][ch] for p in bstops])
    sub = sub * (1 - band[..., None]) + np.clip(bc, 0, 255) * band[..., None]
    base[py:py + t, px:px + s] = np.clip(sub, 0, 255)
    draw_text(base, txt, X + Wl / 2, Y + Hl / 2 - 0.5, 17.5, stops=[(0,(240,222,196)),(1,(198,168,136))], tracking=0.6, shadow=0.45)


def draw_pill(base, X, Y, Wl, Hl, kind, amount, label):
    x0, y0 = P(X), P(Y); w, h = P(Wl), P(Hl)
    r = 11.5 * LOG
    pad = P(12)
    s, t = w + pad * 2, h + pad * 2
    px, py = x0 - pad, y0 - pad
    yy, xx = np.mgrid[0:t, 0:s].astype(np.float32) + 0.5
    gx, gy = xx - pad, yy - pad
    d = sdf_rect(gx, gy, w, h, r)
    inside = np.clip(0.5 - d, 0, 1)
    sub = base[py:py + t, px:px + s].copy()
    sh = np.zeros((t, s), np.float32); dy = int(round(2 * LOG)); sh[dy:, :] = inside[:t - dy, :]
    sh = cv2.GaussianBlur(sh, (0, 0), 4 * LOG) * 0.42
    sub *= (1 - sh[..., None])
    ty = np.clip(gy / h, 0, 1)
    fill = np.zeros((t, s, 3), np.float32)
    fstops = [(0.0, (38, 36, 35)), (0.35, (27, 26, 25)), (0.75, (18, 18, 18)), (1.0, (12, 12, 12))]
    for ch in range(3):
        fill[..., ch] = np.interp(ty, [p[0] for p in fstops], [p[1][ch] for p in fstops])
    # top sheen
    gs = np.exp(-(((gx - w*0.5) / (w * 0.48)) ** 2 + ((gy) / (h * 0.55)) ** 2))
    fill += gs[..., None] * np.array([16, 15, 14], np.float32)
    # subtle red bottom-right corner
    gr = np.exp(-(((gx - (w * 0.86)) / (w * 0.30)) ** 2 + ((gy - (h * 1.02)) / (h * 0.55)) ** 2))
    fill += gr[..., None] * np.array([34, 6.5, 5.5], np.float32)
    sub = sub * (1 - inside[..., None]) + fill * inside[..., None]
    bw = 1.05 * LOG
    inner = np.clip(0.5 - (d + bw), 0, 1)
    band = np.clip(inside - inner, 0, 1)
    bc = np.zeros((t, s, 3), np.float32)
    bstops = [(0.0, (132, 114, 96)), (0.42, (92, 74, 64)), (0.76, (88, 50, 46)), (1.0, (132, 54, 49))]
    for ch in range(3):
        bc[..., ch] = np.interp(ty, [p[0] for p in bstops], [p[1][ch] for p in bstops])
    # top-left specular
    sub = sub * (1 - band[..., None]) + np.clip(bc, 0, 255) * band[..., None]
    base[py:py + t, px:px + s] = np.clip(sub, 0, 255)
    # icon
    if kind == "coin":
        draw_glyph(base, "my_icon_coin", X + 24, Y + Hl / 2, 25, 25,
                   stops=[(0, (240, 222, 190)), (0.5, (204, 174, 134)), (1, (160, 128, 92))], shadow_a=0.5)
    else:
        draw_glyph(base, "my_icon_diamond", X + 24, Y + Hl / 2, 25, 24,
                   stops=[(0, (232, 218, 198)), (0.5, (188, 170, 150)), (1, (140, 122, 110))], shadow_a=0.5)
    # amount & label
    draw_text(base, amount, X + 45, Y + Hl / 2 - 0.5, 27, stops=GOLD_STOPS, anchor="left", tracking=0.6, shadow=0.45)
    draw_text(base, label, X + Wl - 14, Y + Hl / 2 - 0.5, 18, stops=DIM_TXT, anchor="right", tracking=0.5, shadow=0.35)


def draw_club_card(base):
    draw_glass_card(base, 47, 304, 656, 212, 24, top_boost=0.0, red_bottom=0.95)
    # small wine diamond + label
    cx, cy = 73, 330
    pts = np.array([[cx, cy - 4.2], [cx + 4.2, cy], [cx, cy + 4.2], [cx - 4.2, cy]], np.int32) * LOG
    mask = np.zeros((H, W), np.uint8); cv2.fillConvexPoly(mask, pts, 255, cv2.LINE_AA)
    ma = mask.astype(np.float32) / 255.0
    gl = cv2.GaussianBlur(ma, (0, 0), 3 * LOG) * 0.4
    base += gl[..., None] * np.array([130, 26, 24], np.float32) * 0.5
    base[:] = base * (1 - ma[..., None]) + np.array([146, 44, 40], np.float32)[None, None, :] * ma[..., None]
    draw_text(base, "当前俱乐部", 85, 330, 18, stops=[(0,(194,176,152)),(1,(154,136,114))], anchor="left", tracking=0.8, shadow=0.4)
    draw_badge(base, 604, 326, 92, 28, "群主")
    draw_avatar(base, 98, 392, 43.5, 37.8)
    draw_text(base, "A1test", 151, 372, 33, stops=GOLD_STOPS, anchor="left", tracking=0.7, shadow=0.5)
    draw_text(base, "邀请码", 152, 414, 18.5, stops=DIM_TXT, anchor="left", tracking=0.6, shadow=0.35)
    draw_text(base, "115967", 225, 413.5, 21.5, stops=GOLD_STOPS, anchor="left", tracking=0.8, shadow=0.4)
    draw_text(base, "钻石池：", 678, 414, 18.5, stops=DIM_TXT, anchor="right", tracking=0.3, shadow=0.35)
    draw_text(base, "0", 695, 413.5, 21.5, stops=GOLD_STOPS, anchor="right", tracking=0.5, shadow=0.4)
    # divider with center diamond
    y = 447
    x0, x1 = P(72), P(678)
    yy = np.arange(P(y) - 3, P(y) + 4).astype(np.float32)
    prof = np.exp(-((yy - P(y)) / 0.95) ** 2)
    xx = np.linspace(0, 1, x1 - x0, dtype=np.float32)
    fade = np.clip(np.sin(xx * np.pi), 0, 1) ** 0.55 * 0.26
    reg = base[P(y) - 3:P(y) + 4, x0:x1]
    la = prof[:, None] * fade[None, :]
    reg[:] = reg * (1 - la[..., None]) + np.array([196, 172, 140], np.float32)[None, None, :] * la[..., None]
    # center small diamond outline/fill
    cx, cy = 375, y
    pts = np.array([[cx, cy - 3.6], [cx + 3.6, cy], [cx, cy + 3.6], [cx - 3.6, cy]], np.int32) * LOG
    m2 = np.zeros((H, W), np.uint8); cv2.fillConvexPoly(m2, pts, 255, cv2.LINE_AA)
    a2 = m2.astype(np.float32) / 255.0
    base[:] = base * (1 - a2[..., None] * 0.85) + np.array([226, 202, 168], np.float32)[None, None, :] * (a2[..., None] * 0.85)
    draw_text(base, "尚未加入联盟", 83, 481, 21, stops=[(0,(190,180,166)),(1,(152,142,130))], anchor="left", tracking=0.8, shadow=0.4)


def draw_functions_panel(base):
    draw_glass_card(base, 47, 530, 656, 684, 24, top_boost=-1.0, red_bottom=0.9)
    # title
    draw_text(base, "常用功能", 375, 566, 26, stops=GOLD_STOPS, tracking=2.0, shadow=0.5)
    # decorative lines and diamonds
    for side in (-1, 1):
        xa = 375 + side * 64
        xb = 375 + side * 128
        xlo, xhi = sorted((int(P(xa)), int(P(xb))))
        yy = np.arange(P(566) - 2, P(566) + 3).astype(np.float32)
        prof = np.exp(-((yy - P(566)) / 0.9) ** 2)
        xx = np.linspace(0, 1, xhi - xlo, dtype=np.float32)
        if side < 0:
            fade = (xx ** 1.3) * 0.55
        else:
            fade = ((1 - xx) ** 1.3) * 0.55
        reg = base[P(566) - 2:P(566) + 3, xlo:xhi]
        la = prof[:, None] * fade[None, :] * 0.55
        reg[:] = reg * (1 - la[..., None]) + np.array([206, 160, 126], np.float32)[None, None, :] * la[..., None]
    for cx in (304, 446):
        cy = 566
        pts = np.array([[cx, cy - 3.2], [cx + 3.2, cy], [cx, cy + 3.2], [cx - 3.2, cy]], np.int32) * LOG
        m = np.zeros((H, W), np.uint8); cv2.fillConvexPoly(m, pts, 255, cv2.LINE_AA)
        ma = m.astype(np.float32) / 255.0
        base[:] = base * (1 - ma[..., None] * 0.86) + np.array([192, 68, 60], np.float32)[None, None, :] * (ma[..., None] * 0.86)
    cols = [111, 287, 463, 638]
    rows = [658, 864, 1068]
    items = [
        (0, 0, "club_fn_member", 54, 40, "俱乐部成员"),
        (0, 1, "club_fn_earnings", 42, 42, "我的收益"),
        (0, 2, "club_fn_create", 40, 45, "创建联盟"),
        (0, 3, "club_fn_join", 39, 44, "加入联盟"),
        (1, 0, "club_fn_dissolve", 42, 42, "解散俱乐部"),
        (1, 1, "my_fn_03", 43, 39, "赠送金币"),
        (1, 2, "my_fn_04", 43, 39, "金币流向"),
        (1, 3, "my_fn_05", 43, 40, "兑换钻石"),
        (2, 0, "my_fn_06", 40, 43, "钻石流向"),
        (2, 1, "my_fn_07", 40, 42, "我的战绩"),
        (2, 2, "my_fn_08", 42, 42, "系统设置"),
    ]
    for rr, cc, gname, gw, gh, lab in items:
        draw_icon(base, cols[cc], rows[rr], gname, gw, gh, lab)


def draw_ornament(base):
    # subtle divider ornament in lower dark gap (above bottom bar)
    y = 1284
    for side in (-1, 1):
        xa = 375 + side * 26
        xb = 375 + side * 138
        xlo, xhi = sorted((int(P(xa)), int(P(xb))))
        yy = np.arange(P(y) - 2, P(y) + 3).astype(np.float32)
        prof = np.exp(-((yy - P(y)) / 0.9) ** 2)
        xx = np.linspace(0, 1, xhi - xlo, dtype=np.float32)
        fade = ((xx ** 1.4) if side < 0 else ((1 - xx) ** 1.4)) * 0.55
        reg = base[P(y) - 2:P(y) + 3, xlo:xhi]
        la = prof[:, None] * fade[None, :] * 0.38
        reg[:] = reg * (1 - la[..., None]) + np.array([202, 156, 124], np.float32)[None, None, :] * la[..., None]
    cx, cy = 375, y
    pts = np.array([[cx, cy - 5.5], [cx + 5.5, cy], [cx, cy + 5.5], [cx - 5.5, cy]], np.int32) * LOG
    m = np.zeros((H, W), np.uint8); cv2.fillConvexPoly(m, pts, 255, cv2.LINE_AA)
    ma = m.astype(np.float32) / 255.0
    gl = cv2.GaussianBlur(ma, (0, 0), 3.5 * LOG) * 0.5
    base += gl[..., None] * np.array([130, 24, 21], np.float32) * 0.5
    base[:] = base * (1 - ma[..., None] * 0.86) + np.array([166, 48, 44], np.float32)[None, None, :] * (ma[..., None] * 0.86)
    # thin inner diamond
    pts2 = np.array([[cx, cy - 2.4], [cx + 2.4, cy], [cx, cy + 2.4], [cx - 2.4, cy]], np.int32) * LOG
    m2 = np.zeros((H, W), np.uint8); cv2.fillConvexPoly(m2, pts2, 255, cv2.LINE_AA)
    a2 = m2.astype(np.float32) / 255.0
    base[:] = base * (1 - a2[..., None] * 0.6) + np.array([214, 188, 154], np.float32)[None, None, :] * (a2[..., None] * 0.6)


def paste_bottom_bar(base):
    """Keep bottom BAR (pill/NG logo/text) exactly as current screenshot; old bg excluded via feathered mask."""
    cur = np.asarray(Image.open(CUR).convert("RGB")).astype(np.float32)
    y_top = 1402
    crop = cur[y_top:1624]
    hh = crop.shape[0]
    # build logical-resolution mask
    alpha = np.zeros((hh, 750), np.float32)
    ly, lx = np.mgrid[0:hh, 0:750].astype(np.float32) + 0.5
    gy = ly + y_top
    # 1) bottom bar body (from pill/hairline top down)
    a_body = np.clip((gy - 1468) / 10.0, 0, 1)
    # 2) central NG logo circle (with glow) + small title text row
    rr = np.sqrt((lx - 375) ** 2 + (gy - 1483) ** 2)
    a_logo = np.clip((92 - rr) / 8.0, 0, 1) * np.clip((gy - 1406) / 8.0, 0, 1)
    # text "NG POKER CLUB" spans x~258..492, y~1418..1440: keep only bright text pixels
    lum = crop.mean(2)
    a_txt = (np.clip((lum - 78) / (178 - 78), 0, 1)
             * np.clip((lx - 252) / 8, 0, 1) * np.clip((496 - lx) / 8, 0, 1)
             * np.clip((gy - 1412) / 4, 0, 1) * np.clip((1444 - gy) / 4, 0, 1))
    alpha = np.maximum.reduce([a_body, a_logo, a_txt])
    # horizontal edge feather for body rows very close to top
    reg = base[y_top * LOG:H, :]
    crop_im = Image.fromarray(crop.astype(np.uint8)).resize((750 * LOG, hh * LOG), Image.LANCZOS)
    crop2 = np.asarray(crop_im).astype(np.float32)
    alpha_im = Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8)).resize((750 * LOG, hh * LOG), Image.BILINEAR)
    a2 = np.asarray(alpha_im).astype(np.float32) / 255.0
    reg[:] = reg * (1 - a2[..., None]) + crop2 * a2[..., None]


def main():
    print("building bg...")
    base = build_bg()
    print("cards...")
    draw_profile_card(base)
    draw_club_card(base)
    draw_functions_panel(base)
    draw_ornament(base)
    paste_bottom_bar(base)
    out = np.clip(base, 0, 255).astype(np.uint8)
    os.makedirs(OUTDIR, exist_ok=True)
    outp = os.path.join(OUTDIR, "01-我的V10-效果图.png")
    Image.fromarray(out, "RGB").save(outp)
    print("saved", outp, out.shape[1], "x", out.shape[0])


if __name__ == "__main__":
    main()
