# -*- coding: utf-8 -*-
"""V10 系统设置(黑红 NG) 切图生成器。输出 2x PNG 到 assets/V10/07-弹窗/settings/。"""
import os, json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import cv2

ROOT = "/Volumes/SSD/qing"
OUT = os.path.join(ROOT, "assets/V10/07-弹窗/settings")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
BG_DESIGN = "/Users/yy/Library/Application Support/Doubao/ClipboardTemp/8b90d531-e66c-4812-94bc-56fc06f8558e.png"
LOG = 2  # final pixels per logical px

def save_rgba(arr, name):
    """arr: float HxWx4 0..255"""
    a = np.clip(arr, 0, 255).astype(np.uint8)
    p = os.path.join(OUT, name)
    Image.fromarray(a, "RGBA").save(p)
    # sync meta size
    mp = p + ".meta"
    if os.path.exists(mp):
        m = json.load(open(mp, encoding="utf-8"))
        h, w = a.shape[:2]
        m["width"], m["height"] = w, h
        for sm in m.get("subMetas", {}).values():
            if "rawWidth" in sm:
                sm["rawWidth"], sm["rawHeight"] = w, h
                sm["width"], sm["height"] = w, h
        json.dump(m, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("saved", name, a.shape[1], "x", a.shape[0])

def sdf_round_rect(W, H, r):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5
    qx = np.abs(x - W / 2) - (W / 2 - r)
    qy = np.abs(y - H / 2) - (H / 2 - r)
    d = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - r
    return d, x, y

def comp(base_rgb, layer_rgb, alpha):
    a = alpha[..., None]
    return base_rgb * (1 - a) + layer_rgb * a

def screen(base, color, alpha):
    c = np.array(color, np.float32)[None, None, :] / 255.0
    a = alpha[..., None]
    layer = c * a
    return 255.0 * (1.0 - (1.0 - base / 255.0) * (1.0 - layer))

def vgrad(H, W, stops):
    """stops: [(y_frac, (r,g,b)), ...]"""
    ys = np.linspace(0, 1, H, dtype=np.float32)
    xs = [s[0] for s in stops]
    out = np.zeros((H, 3), np.float32)
    for ch in range(3):
        out[:, ch] = np.interp(ys, xs, [s[1][ch] for s in stops])
    return np.broadcast_to(out[:, None, :], (H, W, 3)).copy()

# ---------------- background ----------------
def bezier(p0, p1, p2, p3, n=400):
    t = np.linspace(0, 1, n, dtype=np.float32)[:, None]
    p0, p1, p2, p3 = map(lambda p: np.array(p, np.float32), (p0, p1, p2, p3))
    pts = ((1 - t) ** 3) * p0 + 3 * ((1 - t) ** 2) * t * p1 + 3 * (1 - t) * (t ** 2) * p2 + (t ** 3) * p3
    return np.round(pts * LOG).astype(np.int32)

def wave_layer(W, H, pts, thick, blur, alpha):
    c = np.zeros((H, W), np.float32)
    cv2.polylines(c, [pts.reshape(-1, 1, 2)], False, 1.0, int(max(1, round(thick * LOG))), cv2.LINE_AA)
    if blur > 0:
        c = cv2.GaussianBlur(c, (0, 0), blur * LOG)
    return c * alpha

def add_wave(rgb, W, H, controls, strength=1.0):
    pts = bezier(*controls)
    # wide dark red halo
    rgb = screen(rgb, (190, 22, 18), wave_layer(W, H, pts, 7, 15, 0.20 * strength))
    # medium glow
    rgb = screen(rgb, (255, 55, 40), wave_layer(W, H, pts, 2.6, 4.0, 0.30 * strength))
    # bright core
    rgb = screen(rgb, (255, 118, 90), wave_layer(W, H, pts, 0.95, 0.7, 0.90 * strength))
    return rgb

def build_bg():
    W, H = 750 * LOG, 1624 * LOG
    rgb = vgrad(H, W, [(0.0, (17, 17, 18)), (0.10, (14, 14, 15)), (0.34, (11, 11, 12)),
                       (0.58, (8, 8, 9)), (0.78, (9, 9, 10)), (1.0, (12, 12, 13))])
    # subtle center soft light
    d, x, y = sdf_round_rect(W, H, 1)
    cx, cy = W * 0.5, H * 0.40
    g = np.exp(-(((x - cx) / (W * 0.42)) ** 2 + ((y - cy) / (H * 0.25)) ** 2))
    rgb += g[..., None] * np.array([5.5, 5.2, 5.4], np.float32)
    # waves top-right
    top_curves = [
        ((320, 104), (470, 94), (620, 54), (772, -8)),
        ((430, 88), (540, 70), (660, 28), (772, -14)),
        ((560, 84), (640, 66), (710, 36), (762, 4)),
    ]
    for i, c in enumerate(top_curves):
        rgb = add_wave(rgb, W, H, c, 0.42 if i == 2 else (0.52 if i == 1 else 1.12))
    # waves bottom
    bot_curves = [
        ((-40, 1602), (250, 1608), (430, 1525), (775, 1450)),
        ((-20, 1628), (260, 1650), (500, 1490), (790, 1388)),
        ((170, 1632), (390, 1595), (590, 1505), (800, 1432)),
        ((-30, 1548), (180, 1562), (405, 1500), (720, 1440)),
    ]
    for i, c in enumerate(bot_curves):
        rgb = add_wave(rgb, W, H, c, 0.72 if i == 0 else (0.72 if i == 1 else (0.34 if i == 2 else 0.26)))
    # soft red ambient at wave crossings
    for (wx, wy, rx, ry, amp) in [(650, 30, 170, 90, 16), (470, 1500, 170, 120, 8), (450, 1506, 62, 28, 20)]:
        gg = np.exp(-(((x - wx * LOG) / (rx * LOG)) ** 2 + ((y - wy * LOG) / (ry * LOG)) ** 2))
        rgb += gg[..., None] * np.array([amp, amp * 0.14, amp * 0.12], np.float32)
    # vignette edges subtle
    vx = np.abs(x / W - 0.5) * 2
    vy = np.abs(y / H - 0.5) * 2
    vig = np.clip((vx ** 2.4 + vy ** 2.6) * 0.5, 0, 1)
    rgb *= (1.0 - 0.28 * vig)[..., None]
    # film grain
    rng = np.random.default_rng(7)
    noise = rng.normal(0, 1.15, (H, W, 1)).astype(np.float32)
    rgb = rgb + noise
    rgb = np.clip(rgb, 0, 255)
    out = np.zeros((H, W, 4), np.float32)
    out[..., :3] = rgb
    out[..., 3] = 255
    save_rgba(out, "st_bg.png")

# ---------------- top bar ----------------
def build_topbar():
    W, H = 750 * LOG, 108 * LOG
    ys = np.linspace(0, 1, H, dtype=np.float32)
    alpha = np.interp(ys, [0, 0.45, 0.92, 1.0], [0.06, 0.10, 0.20, 0.22])
    out = np.zeros((H, W, 4), np.float32)
    out[..., 0], out[..., 1], out[..., 2] = 8, 8, 9
    out[..., 3] = alpha[:, None] * 255
    # hairline at logical y=106.2..107.6
    y0, y1 = 105.6 * LOG, 107.4 * LOG
    yy = np.arange(H, dtype=np.float32)
    line = np.clip(1 - np.abs(yy - (y0 + y1) / 2) / ((y1 - y0) / 2), 0, 1)
    glow = np.exp(-((yy - (y0 + y1) / 2) / (2.2 * LOG)) ** 2) * 0.35
    xx = np.linspace(0, 1, W, dtype=np.float32)
    xfade = np.interp(xx, [0, 0.08, 0.9, 1], [0.55, 1.0, 1.0, 0.7])[None, :]
    la = np.clip(line[:, None] * 0.62 + glow[:, None] * 0.35, 0, 1) * xfade
    for ch, col in enumerate((190, 182, 172)):
        out[..., ch] = out[..., ch] * (1 - la) + col * la
    out[..., 3] = np.maximum(out[..., 3], la * 255)
    out[..., 3] = np.clip(out[..., 3], 0, 255)
    save_rgba(out, "st_topbar.png")

# ---------------- panel ----------------
def build_panel():
    W, H = 708 * LOG, 968 * LOG
    r = 23 * LOG
    d, x, y = sdf_round_rect(W, H, r)
    inside = np.clip(0.5 - d, 0, 1)
    # base vertical gradient
    stops = [(0.0, (62, 59, 59)), (8/968, (47, 45, 45)), (25/968, (36, 35, 35)), (55/968, (30, 30, 29)),
             (110/968, (24, 24, 23)), (220/968, (17, 16, 16)), (500/968, (13, 13, 13)),
             (900/968, (11, 11, 11)), (1.0, (10, 10, 10))]
    rgb = vgrad(H, W, stops)
    # soft top sheen
    g = np.exp(-(((x - W * 0.5) / (W * 0.44)) ** 2 + ((y - 18 * LOG) / (150 * LOG)) ** 2))
    rgb += g[..., None] * np.array([20, 19, 18], np.float32)
    # bottom red glow
    gb = np.exp(-(((x - W * 0.5) / (W * 0.46)) ** 2 + ((y - (H + 26 * LOG)) / (92 * LOG)) ** 2))
    rgb += gb[..., None] * np.array([22, 5, 4], np.float32)
    gb2 = np.exp(-(((x - W * 0.5) / (W * 0.20)) ** 2 + ((y - H) / (26 * LOG)) ** 2))
    rgb += gb2[..., None] * np.array([26, 7, 5], np.float32)
    # fine diagonal inner glow upper-left
    gd = np.exp(-(((x - W * 0.18) / (W * 0.35)) ** 2 + ((y - 60 * LOG) / (120 * LOG)) ** 2))
    rgb += gd[..., None] * np.array([9, 9, 8], np.float32)
    # border
    bw = 1.55 * LOG
    outer = np.clip(0.5 - d, 0, 1)
    inner_d = d + bw
    inner = np.clip(0.5 - inner_d, 0, 1)
    band = np.clip(outer - inner, 0, 1)
    # side/top/bottom gradient color
    top_c = np.array([152, 124, 117], np.float32)
    mid_c = np.array([100, 56, 60], np.float32)
    bot_c = np.array([150, 74, 68], np.float32)
    ty = np.clip(y / H, 0, 1)
    bcol = np.zeros((H, W, 3), np.float32)
    for ch in range(3):
        bcol[..., ch] = np.where(ty < 0.5, np.interp(ty * 2, [0, 1], [top_c[ch], mid_c[ch]]),
                                 np.interp((ty - 0.5) * 2, [0, 1], [mid_c[ch], bot_c[ch]]))
    # bottom center hot bright edge
    hot = np.exp(-(((x - W * 0.5) / (W * 0.18)) ** 2)) * np.clip((ty - 0.86) / 0.14, 0, 1)
    bcol = bcol * (1 - hot[..., None] * 0.50) + np.array([248, 136, 122], np.float32)[None, None, :] * hot[..., None] * 0.50
    # top bright center line
    ht = np.exp(-(((x - W * 0.5) / (W * 0.36)) ** 2)) * np.clip(1 - ty / 0.10, 0, 1)
    bcol = bcol * (1 - ht[..., None] * 0.35) + np.array([235, 215, 205], np.float32)[None, None, :] * ht[..., None] * 0.35
    rgb = comp(rgb, bcol, band * 0.96)
    # inner soft bevel under top border
    bev = np.exp(-((np.maximum(-d, 0) - 4.2 * LOG) / (3.0 * LOG)) ** 2) * np.clip(1 - y / (80 * LOG), 0, 1)
    bev *= np.exp(-(((x - W * 0.5) / (W * 0.48)) ** 2))
    rgb += bev[..., None] * np.array([20, 18, 17], np.float32)
    # subtle noise
    rng = np.random.default_rng(3)
    rgb += rng.normal(0, 0.9, (H, W, 1)).astype(np.float32)
    out = np.zeros((H, W, 4), np.float32)
    out[..., :3] = np.clip(rgb, 0, 255)
    out[..., 3] = inside * 255
    save_rgba(out, "st_panel.png")

# ---------------- row ----------------
def build_row(name, strong=1.0):
    W, H = 662 * LOG, 107 * LOG
    r = 21 * LOG
    d, x, y = sdf_round_rect(W, H, r)
    inside = np.clip(0.5 - d, 0, 1)
    stops = [(0.0, (46, 45, 44)), (2/107, (38, 37, 36)), (8/107, (33, 32, 32)),
             (22/107, (29, 29, 28)), (45/107, (20, 20, 19)), (70/107, (15, 15, 15)),
             (90/107, (13, 13, 14)), (1.0, (11, 11, 12))]
    rgb = vgrad(H, W, stops)
    # top-left soft light
    g = np.exp(-(((x - W * 0.42) / (W * 0.46)) ** 2 + ((y - 8 * LOG) / (52 * LOG)) ** 2))
    rgb += g[..., None] * np.array([7, 7, 6], np.float32)
    # top gloss thin
    gl = np.exp(-(((x - W * 0.40) / (W * 0.34)) ** 2 + ((y - 1.4 * LOG) / (2.2 * LOG)) ** 2))
    rgb += gl[..., None] * np.array([9, 9, 8], np.float32)
    # bottom-right red glow
    rx, ry = W * 0.94, H * 0.90
    gr = np.exp(-(((x - rx) / (128 * LOG)) ** 2 + ((y - ry) / (78 * LOG)) ** 2))
    rgb += gr[..., None] * (np.array([52, 9, 9], np.float32) * strong)
    # bottom edge red tint toward right
    ge = np.clip((x / W - 0.35) / 0.65, 0, 1) ** 1.6 * np.exp(-((y - H) / (20 * LOG)) ** 2)
    rgb += ge[..., None] * (np.array([18, 3, 3], np.float32) * strong)
    # border band
    bw = 1.35 * LOG
    outer = np.clip(0.5 - d, 0, 1)
    inner = np.clip(0.5 - (d + bw), 0, 1)
    band = np.clip(outer - inner, 0, 1)
    ty = np.clip(y / H, 0, 1)
    top_c = np.array([118, 114, 109], np.float32)
    mid_c = np.array([78, 74, 72], np.float32)
    bot_c = np.array([86, 82, 77], np.float32)
    bcol = np.zeros((H, W, 3), np.float32)
    for ch in range(3):
        bcol[..., ch] = np.where(ty < 0.35, np.interp(ty / 0.35, [0, 1], [top_c[ch], mid_c[ch]]),
                                 np.interp((ty - 0.35) / 0.65, [0, 1], [mid_c[ch], bot_c[ch]]))
    # top center bright highlight
    ht = np.exp(-(((x - W * 0.42) / (W * 0.30)) ** 2)) * np.clip(1 - ty / 0.16, 0, 1)
    bcol = bcol * (1 - ht[..., None] * 0.40) + np.array([205, 200, 192], np.float32)[None, None, :] * ht[..., None] * 0.40
    # red corner border
    hr = np.exp(-(((x - W * 0.94) / (W * 0.20)) ** 2 + ((y - H * 0.92) / (H * 0.55)) ** 2))
    bcol = bcol * (1 - hr[..., None] * 0.42) + np.array([166, 66, 60], np.float32)[None, None, :] * hr[..., None] * 0.42
    rgb = comp(rgb, bcol, band * 0.95)
    # inner bottom-right red rim glow
    inner_rim = np.exp(-((np.maximum(-d, 0) - 3.2 * LOG) / (2.4 * LOG)) ** 2) * hr
    rgb += inner_rim[..., None] * np.array([64, 15, 13], np.float32) * 0.45
    # subtle grain
    rng = np.random.default_rng(11)
    rgb += rng.normal(0, 0.8, (H, W, 1)).astype(np.float32)
    out = np.zeros((H, W, 4), np.float32)
    out[..., :3] = np.clip(rgb, 0, 255)
    out[..., 3] = inside * 255
    save_rgba(out, name)

# ---------------- hline ----------------
def build_hline():
    W, H = 654 * LOG, 2 * LOG
    xs = np.linspace(0, 1, W, dtype=np.float32)
    fade = np.interp(xs, [0, 0.12, 0.5, 0.88, 1], [0.0, 0.35, 0.95, 0.35, 0.0])
    ys = np.linspace(0, 1, H, dtype=np.float32)
    yy = np.clip(1 - np.abs(ys[:, None] - 0.5) / 0.5, 0, 1) ** 0.6
    a = fade[None, :] * yy
    out = np.zeros((H, W, 4), np.float32)
    out[..., 0], out[..., 1], out[..., 2] = 188, 166, 138
    out[..., 3] = np.clip(a, 0, 1) * 205
    save_rgba(out, "st_hline.png")

# ---------------- text rendering ----------------
def text_mask(txt, font_px, stroke_px, tracking_px):
    """render at 4x logical (2x of final 2x), return float alpha array cropped to ink"""
    ss = 2
    font = ImageFont.truetype(FONT, int(round(font_px * ss)))
    sw = int(round(stroke_px * ss))
    tr = tracking_px * ss
    advs = [font.getlength(ch) for ch in txt]
    total = sum(advs) + tr * (len(txt) - 1)
    margin = int(font_px * ss * 1.2)
    cw, chh = int(total + margin * 2), int(font_px * ss * 3 + margin * 2)
    layer = Image.new("L", (cw, chh), 0)
    dr = ImageDraw.Draw(layer)
    x = margin
    y = margin
    for ch, adv in zip(txt, advs):
        dr.text((x, y), ch, font=font, fill=255, stroke_width=sw, stroke_fill=255)
        x += adv + tr
    bb = layer.getbbox()
    layer = layer.crop(bb)
    # downsample 2x
    w2 = max(1, int(round(layer.width / ss)))
    h2 = max(1, int(round(layer.height / ss)))
    layer = layer.resize((w2, h2), Image.LANCZOS)
    return np.asarray(layer, np.float32) / 255.0

def gradient_text_sprite(txt, font_px, stroke_px, tracking_px, canvas_h, pad_x,
                          stops=None, shadow=True, canvas_w=None):
    """returns RGBA float image; canvas_h/pad_x in final 2x px. ink centered."""
    if stops is None:
        stops = [(0.0, (246, 236, 223)), (0.30, (232, 217, 199)), (0.65, (214, 194, 172)), (1.0, (190, 167, 144))]
    m = text_mask(txt, font_px, stroke_px, tracking_px)
    ih, iw = m.shape
    Wc = canvas_w if canvas_w else iw + pad_x * 2
    Hc = canvas_h
    canvas = np.zeros((Hc, Wc, 4), np.float32)
    x0 = (Wc - iw) // 2
    y0 = (Hc - ih) // 2
    # shadow
    if shadow:
        pad = 8
        sm = np.zeros((Hc + pad * 2, Wc + pad * 2), np.float32)
        sy, sx = y0 + pad + 3, x0 + pad
        y1, x1 = min(sm.shape[0], sy + ih), min(sm.shape[1], sx + iw)
        sm[sy:y1, sx:x1] = m[:y1 - sy, :x1 - sx]
        sm = cv2.GaussianBlur(sm, (0, 0), 2.4)[pad:pad + Hc, pad:pad + Wc] * 0.45
        canvas[..., 3] = sm * 255
    # text gradient
    fill = np.zeros((ih, iw, 3), np.float32)
    v = np.linspace(0, 1, ih, dtype=np.float32)
    for ch in range(3):
        fill[..., ch] = np.interp(v, [s[0] for s in stops], [s[1][ch] for s in stops])[:, None]
    # subtle top inner highlight
    hl = np.exp(-((v - 0.12) / 0.18) ** 2)[:, None] * 6
    fill = np.clip(fill + hl[..., None], 0, 255)
    region = canvas[y0:y0 + ih, x0:x0 + iw]
    a = m
    region[..., :3] = region[..., :3] * (1 - a[..., None]) + fill * a[..., None]
    region[..., 3] = np.maximum(region[..., 3], a * 255) + (1 - a) * region[..., 3] * (region[..., 3] > 0)
    # normalize alpha composite: premultiplied? We output straight RGBA for textured sprites; shadow+text overlapping fine:
    # recompute properly as straight alpha
    if shadow:
        # combine shadow (black, alpha sm) and text (fill, alpha m)
        out = np.zeros((Hc, Wc, 4), np.float32)
        # shadow first
        out[..., 3] = sm
        # text over
        ta = np.zeros((Hc, Wc), np.float32)
        trgb = np.zeros((Hc, Wc, 3), np.float32)
        ta[y0:y0 + ih, x0:x0 + iw] = m
        trgb[y0:y0 + ih, x0:x0 + iw] = fill
        outa = ta + out[..., 3] * (1 - ta)
        # premult blend
        # black shadow -> rgb only from text
        out[..., :3] = np.where(outa[..., None] > 0, trgb * ta[..., None] / np.maximum(outa[..., None], 1e-5), 0)
        out[..., 3] = outa * 255
        canvas = out
    else:
        canvas = np.zeros((Hc, Wc, 4), np.float32)
        canvas[..., :3] = 0
        ta = np.zeros((Hc, Wc), np.float32)
        trgb = np.zeros((Hc, Wc, 3), np.float32)
        ta[y0:y0 + ih, x0:x0 + iw] = m
        trgb[y0:y0 + ih, x0:x0 + iw] = fill
        canvas[..., :3] = trgb
        canvas[..., 3] = ta * 255
    return np.clip(canvas, 0, 255), iw, ih

def build_texts():
    # top page title
    img, iw, ih = gradient_text_sprite("系统设置", 74, 0.7, 1.0, 56 * LOG, 26 * LOG)
    save_rgba(img, "st_title.png")
    # panel header title (same filename currently reused by both nodes!) -> share one sprite. Need separate images?
    # Both [2645] panel title and [2674] top title reference same uuid st_title.png, so cannot differentiate sizes by texture.
    # We keep top title asset st_title.png (used top). Panel header uses new st_title_panel.png? Better add new resource or reuse st_title with node scale.
    # We'll create st_title_panel.png with new meta, and prefab panel title will point to new asset? Simpler: use existing st_title for BOTH with node sizes same texture; text identical but design sizes differ (top 37 logical vs panel 32 logical).
    # So create separate st_title_panel.png.
    img2, iw2, ih2 = gradient_text_sprite("系统设置", 68, 0.6, 1.0, 48 * LOG, 19 * LOG)
    save_rgba(img2, "st_title_panel.png")
    names = {
        "st_n_login.png": "修改登陆密码",
        "st_n_trade.png": "交易密码",
        "st_n_voice.png": "聊天语音",
        "st_n_audio.png": "游戏音效",
        "st_n_security.png": "防盗号",
        "st_n_switch.png": "切换账号",
    }
    for fn, txt in names.items():
        img, iw, ih = gradient_text_sprite(txt, 56, 0.6, 0.8, 56 * LOG, 11 * LOG)
        save_rgba(img, fn)
        print(fn, "ink2x", iw, ih)

# ---------------- toggle ----------------
def build_switches():
    W, H = 108 * LOG, 45 * LOG
    r = H / 2
    d, x, y = sdf_round_rect(W, H, r)
    inside = np.clip(0.5 - d, 0, 1)
    xs = x / W
    for on in (True, False):
        # track base horizontal gradient
        if on:
            stops = [(0.0, (13, 13, 13)), (0.28, (19, 15, 15)), (0.50, (40, 18, 18)),
                     (0.70, (95, 26, 26)), (0.86, (166, 44, 42)), (1.0, (112, 30, 30))]
        else:
            stops = [(0.0, (17, 16, 15)), (0.55, (15, 14, 14)), (0.85, (28, 16, 16)), (1.0, (42, 20, 20))]
        rgb = np.zeros((H, W, 3), np.float32)
        for ch in range(3):
            rgb[..., ch] = np.interp(xs, [s[0] for s in stops], [s[1][ch] for s in stops])
        # subtle top gloss line inside
        g = np.exp(-((y - 5 * LOG) / (3.5 * LOG)) ** 2) * np.clip((x - W * 0.18) / (W * 0.65), 0, 1)
        rgb += g[..., None] * (np.array([42, 30, 26], np.float32) if on else np.array([18, 16, 15], np.float32))
        # bottom inner shade
        rgb -= (np.clip((y - H * 0.55) / (H * 0.45), 0, 1) ** 1.5)[..., None] * np.array([14, 8, 8], np.float32) * 0.5
        # border 1.3 logical
        bw = 1.25 * LOG
        outer = np.clip(0.5 - d, 0, 1)
        inner = np.clip(0.5 - (d + bw), 0, 1)
        band = np.clip(outer - inner, 0, 1)
        if on:
            bc0, bc1 = np.array([150, 138, 124], np.float32), np.array([255, 110, 88], np.float32)
        else:
            bc0, bc1 = np.array([125, 114, 104], np.float32), np.array([130, 56, 52], np.float32)
        bcol = bc0[None, None, :] * (1 - xs[..., None]) + bc1[None, None, :] * xs[..., None]
        rgb = comp(rgb, bcol, band * 0.92)
        # knob
        if on:
            kcx, kcy, kr = 85.5, 22.5, 17.0
        else:
            kcx, kcy, kr = 22.5, 22.5, 17.0
        kd = np.sqrt((x / LOG - kcx) ** 2 + (y / LOG - kcy) ** 2) - kr
        ka = np.clip(0.5 - kd * LOG, 0, 1)
        # drop shadow under knob
        kds = np.sqrt((x / LOG - (kcx + 0.8)) ** 2 + (y / LOG - (kcy + 2.0)) ** 2) - kr
        sh = np.clip(0.5 - kds * LOG, 0, 1) * 0.55
        rgb = rgb * (1 - sh[..., None] * 0.6)
        # knob gradient vertical
        kv = np.clip((y / LOG - (kcy - kr)) / (2 * kr), 0, 1)
        if on:
            kst = [(0.0, (250, 240, 226)), (0.35, (232, 213, 192)), (0.72, (197, 174, 150)), (1.0, (158, 131, 108))]
        else:
            kst = [(0.0, (236, 224, 208)), (0.35, (212, 194, 172)), (0.72, (176, 154, 132)), (1.0, (136, 112, 92))]
        krgb = np.zeros((H, W, 3), np.float32)
        for ch in range(3):
            krgb[..., ch] = np.interp(kv, [s[0] for s in kst], [s[1][ch] for s in kst])
        # radial highlight upper-left
        hx, hy = kcx - 5.5, kcy - 7.0
        hg = np.exp(-(((x / LOG - hx) / 8.0) ** 2 + ((y / LOG - hy) / 7.0) ** 2))
        krgb += hg[..., None] * np.array([38, 35, 31], np.float32)
        # rim: top bright, bottom dark
        rimw = 0.9
        rim = np.clip(1 - np.abs(kd + rimw) / rimw, 0, 1)
        rim_top = np.clip(1 - kv * 1.8, 0, 1)
        rim_col = np.array([255, 248, 236], np.float32)[None, None, :] * rim_top[..., None] + \
                  np.array([98, 72, 54], np.float32)[None, None, :] * (1 - rim_top[..., None])
        krgb = krgb * (1 - rim[..., None] * 0.42) + rim_col * rim[..., None] * 0.42
        rgb = comp(rgb, krgb, ka)
        out = np.zeros((H, W, 4), np.float32)
        out[..., :3] = np.clip(rgb, 0, 255)
        out[..., 3] = inside * 255
        save_rgba(out, "st_sw_on.png" if on else "st_sw_off.png")


# ---------------- cream-tinted icons ----------------
def build_icons():
    import uuid
    srcs = {
        "st_ic_login.png": "settings_v8_icon_login.png",
        "st_ic_trade.png": "settings_v8_icon_trade.png",
        "st_ic_voice.png": "settings_v8_icon_voice.png",
        "st_ic_audio.png": "settings_v8_icon_audio.png",
        "st_ic_security.png": "settings_v8_icon_security.png",
        "st_ic_logout.png": "settings_v8_icon_logout.png",
        "st_ic_gear.png": "settings_v8_icon_gear.png",
        "st_ic_chevron.png": "settings_v8_icon_chevron.png",
        "st_ic_back.png": "wallet_header_back_v8.png",
    }
    for dst, src in srcs.items():
        im = Image.open(os.path.join(ROOT, "assets/V7", src)).convert("RGBA")
        arr = np.asarray(im).astype(np.float32)
        rgb, a = arr[..., :3], arr[..., 3]
        lum = rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114
        cream = np.stack([lum * 1.08 + 10, lum * 0.94 + 8, lum * 0.78 + 6], axis=-1)
        new = np.clip(rgb * 0.35 + cream * 0.65, 0, 255)
        out = np.concatenate([new, a[..., None]], axis=-1).astype(np.uint8)
        outp = os.path.join(OUT, dst)
        Image.fromarray(out, "RGBA").save(outp)
        mp = outp + ".meta"
        h, w = out.shape[:2]
        base = os.path.splitext(dst)[0]
        if os.path.exists(mp):
            m = json.load(open(mp, encoding="utf-8"))
            m["width"], m["height"] = w, h
            sm = m["subMetas"][base]
            sm["width"], sm["height"] = w, h
            sm["rawWidth"], sm["rawHeight"] = w, h
        else:
            ns = uuid.UUID("8f6a0c62-2f1d-4d6a-9a37-3a5c6f0a2719")
            u1 = str(uuid.uuid5(ns, "tex/" + base))
            u2 = str(uuid.uuid5(ns, "sf/" + base))
            m = {
                "ver": "2.3.7", "uuid": u1, "importer": "texture", "type": "sprite",
                "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
                "genMipmaps": False, "packable": False, "width": w, "height": h,
                "platformSettings": {},
                "subMetas": {base: {
                    "ver": "1.0.6", "uuid": u2, "importer": "sprite-frame",
                    "rawTextureUuid": u1, "trimType": "none", "trimThreshold": 1,
                    "rotated": False, "offsetX": 0, "offsetY": 0, "trimX": 0, "trimY": 0,
                    "width": w, "height": h, "rawWidth": w, "rawHeight": h,
                    "borderTop": 0, "borderBottom": 0, "borderLeft": 0, "borderRight": 0,
                    "subMetas": {}
                }}
            }
        json.dump(m, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print("icon", dst, w, h, m["subMetas"][base]["uuid"])


if __name__ == "__main__":
    build_bg()
    build_topbar()
    build_panel()
    build_row("st_row.png", 1.0)
    build_row("st_row_exit.png", 1.05)
    build_hline()
    build_texts()
    build_switches()
    build_icons()
