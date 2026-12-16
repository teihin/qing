# -*- coding: utf-8 -*-
import os, json, uuid, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/11-游戏设置")
OUT = os.path.join(ROOT, "assets/V10/11-游戏设置/settings")
os.makedirs(OUT, exist_ok=True)
IDS_PATH = os.path.join(SRC, "settings_ids.json")
IDS = json.load(open(IDS_PATH, encoding="utf-8"))["ids"] if os.path.exists(IDS_PATH) else {}

S = 3

def vgrad(w, h, stops):
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    ys = np.linspace(0, 1, h)
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]; t1, c1 = stops[i + 1]
        m = (ys >= t0) & (ys <= t1)
        k = (ys[m] - t0) / max(1e-6, t1 - t0)
        a0 = c0[3] if len(c0) > 3 else 255; a1 = c1[3] if len(c1) > 3 else 255
        for ch, (v0, v1) in enumerate([(c0[0], c1[0]), (c0[1], c1[1]), (c0[2], c1[2]), (a0, a1)]):
            arr[m, :, ch] = (v0 + (v1 - v0) * k)[:, None]
    return Image.fromarray(arr, "RGBA")

def rrect_mask(w, h, r):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), int(r), fill=255)
    return m

def put_round(cv, box, r, stops, border=None, bw=1.5, inner=None, iw=1.0, inset=5, glow=None):
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0: return
    if glow:
        col, al, blur, pad = glow
        gp = int((pad + blur * 3) * S)
        gm = Image.new("RGBA", (w + gp * 2, h + gp * 2), (0, 0, 0, 0))
        ImageDraw.Draw(gm).rounded_rectangle((gp, gp, gp + w - 1, gp + h - 1), int(r), outline=(col[0], col[1], col[2], al), width=max(1, int(bw * S)))
        cv.alpha_composite(gm.filter(ImageFilter.GaussianBlur(blur * S)), (x0 - gp, y0 - gp))
    m = rrect_mask(w, h, r)
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if isinstance(stops, Image.Image):
        lay.paste(stops.resize((w, h), Image.LANCZOS), (0, 0), m)
    else:
        lay.paste(vgrad(w, h, stops), (0, 0), m)
    if border:
        bm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), int(r), outline=255, width=max(1, int(round(bw * S))))
        bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        bd.paste(vgrad(w, h, border) if not isinstance(border, tuple) else Image.new("RGBA", (w, h), border), (0, 0), bm)
        lay.alpha_composite(bd)
    if inner:
        ins = int(inset * S)
        iw2 = w - ins * 2; ih2 = h - ins * 2
        if iw2 > 4 and ih2 > 4:
            im = Image.new("L", (w, h), 0)
            ImageDraw.Draw(im).rounded_rectangle((ins, ins, w - 1 - ins, h - 1 - ins), max(1, int(r - inset)), outline=255, width=max(1, int(round(iw * S))))
            idr = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            idr.paste(vgrad(w, h, inner), (0, 0), im)
            lay.alpha_composite(idr)
    cv.alpha_composite(lay, (x0, y0))


def overlay_rrect(cv, box, r, fill):
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).rounded_rectangle([int(v * S) for v in box], int(r * S), fill=fill)
    cv.alpha_composite(lay)

def save_asset(name, img, border=0, SAVE=True):
    w, h = img.size
    if not SAVE:
        return
    img.save(os.path.join(OUT, name + ".png"))
    info = {"uuid": str(uuid.uuid4()), "sf": str(uuid.uuid4()), "w": w, "h": h}
    IDS[name] = info
    meta = {"ver": "2.3.7", "uuid": info["uuid"], "importer": "texture", "type": "sprite",
            "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
            "genMipmaps": False, "packable": False, "width": w, "height": h, "platformSettings": {},
            "subMetas": {name: {"ver": "1.0.6", "uuid": info["sf"], "importer": "sprite-frame",
                                "rawTextureUuid": info["uuid"], "trimType": "none", "trimThreshold": 1,
                                "rotated": False, "offsetX": 0, "offsetY": 0, "trimX": 0, "trimY": 0,
                                "width": w, "height": h, "rawWidth": w, "rawHeight": h,
                                "borderTop": border, "borderBottom": border, "borderLeft": border, "borderRight": border,
                                "subMetas": {}}}}
    json.dump(meta, open(os.path.join(OUT, name + ".png.meta"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def canvas(w, h):
    return Image.new("RGBA", (int(w * S), int(h * S)), (0, 0, 0, 0))

def finish(cv, name, w, h, border=0, rotate90=False):
    out = cv.resize((w, h), Image.LANCZOS)
    save_asset(name, out, border)

# ---------------------------------------------------------------- backgrounds
def make_bg():
    w, h = 750, 1624
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # base vertical: very dark wine
    top = np.array([26, 15, 16], dtype=np.float32)
    mid = np.array([15, 9, 11], dtype=np.float32)
    bot = np.array([10, 6, 8], dtype=np.float32)
    t = yy / (h - 1)
    arr = np.where((t < 0.45)[..., None], top + (mid - top) * (t / 0.45)[..., None],
                   mid + (bot - mid) * ((t - 0.45) / 0.55)[..., None])
    # red glow top right + top center
    def glow(cx, cy, rx, ry, color, strength):
        d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
        g = np.exp(-d * 2.2) * strength
        return g[..., None] * (np.array(color, dtype=np.float32) - arr)
    arr += glow(650, 40, 260, 300, [215, 52, 44], 0.72)
    arr += glow(110, 180, 260, 320, [110, 24, 30], 0.5)
    arr += glow(375, 300, 480, 360, [64, 16, 20], 0.38)
    # diagonal soft beams (art-deco light streaks)
    for (x0, slope, width, color, strength) in [(80, 0.55, 46, [150, 38, 38], 0.20), (640, -0.42, 64, [196, 58, 44], 0.22)]:
        d = (xx - (x0 + slope * yy)) / width
        beam = np.exp(-(d ** 2) * 1.4) * np.clip(1.0 - yy / (h * 0.9), 0, 1) * strength
        arr += beam[..., None] * (np.array(color, dtype=np.float32) - arr)
    # subtle radial vignette
    dx = (xx - w / 2) / (w * 0.72); dy = (yy - h * 0.45) / (h * 0.72)
    vig = np.clip(1.0 - (dx * dx + dy * dy) * 0.55, 0.55, 1.0)
    arr *= vig[..., None]
    rng = np.random.default_rng(20261216)
    arr += rng.normal(0, 1.5, (h, w, 1))
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr, "RGB").convert("RGBA")
    save_asset("bg_settings", im)

def make_topbar():
    w, h = 750, 92
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    top = np.array([40, 18, 20], dtype=np.float32); bot = np.array([18, 10, 12], dtype=np.float32)
    t = yy / (h - 1)
    arr = top + (bot - top) * t[..., None]
    d = ((xx - 650) / 260) ** 2 + ((yy - 4) / 120) ** 2
    arr += (np.exp(-d * 2.0) * 0.8)[..., None] * (np.array([170, 42, 36], dtype=np.float32) - arr)
    # bottom border red-gold line
    line = np.array([198, 70, 58], dtype=np.float32)
    arr[h - 3:h, :, :] = arr[h - 3:h, :, :] * 0.25 + line * 0.75
    arr[h - 2:h, :, :] = line
    arr[h - 1:h, :, :] = np.array([86, 22, 24], dtype=np.float32)
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    save_asset("topbar_bg", Image.fromarray(arr, "RGB").convert("RGBA"))

# ---------------------------------------------------------------- 9-slice panels
def make_panel():
    n = 128; cv = canvas(n, n)
    put_round(cv, (0, 0, n * S, n * S), 22 * S,
              [(0, (58, 25, 28, 250)), (0.22, (38, 18, 21, 250)), (0.7, (25, 13, 16, 250)), (1, (15, 9, 11, 250))],
              border=[(0, (236, 102, 82, 255)), (0.5, (188, 54, 48, 255)), (1, (98, 18, 24, 255))], bw=2.2,
              inner=[(0, (250, 210, 150, 150)), (0.55, (190, 122, 82, 110)), (1, (120, 64, 52, 80))], iw=1.0, inset=5,
              glow=((255, 60, 60), 50, 2.0, 4))
    # corner gold bevel brackets
    d = ImageDraw.Draw(cv)
    g1 = (255, 222, 164, 235); g2 = (214, 152, 88, 210)
    L = 20 * S; inset = 2 * S; r = 22 * S; th = 2 * S
    # top-left
    d.arc((inset, inset, inset + r * 2, inset + r * 2), 180, 270, fill=g1, width=th)
    d.line((inset + r, inset, inset + r + L, inset), fill=g1, width=th)
    d.line((inset, inset + r, inset, inset + r + L), fill=g1, width=th)
    # top-right
    d.arc((n * S - inset - r * 2, inset, n * S - inset, inset + r * 2), 270, 360, fill=g1, width=th)
    d.line((n * S - inset - r - L, inset, n * S - inset - r, inset), fill=g1, width=th)
    d.line((n * S - inset, inset + r, n * S - inset, inset + r + L), fill=g2, width=th)
    # bottom-left
    d.arc((inset, n * S - inset - r * 2, inset + r * 2, n * S - inset), 90, 180, fill=g2, width=th)
    d.line((inset, n * S - inset - r - L, inset, n * S - inset - r), fill=g2, width=th)
    d.line((inset + r, n * S - inset, inset + r + L, n * S - inset), fill=g2, width=th)
    # bottom-right
    d.arc((n * S - inset - r * 2, n * S - inset - r * 2, n * S - inset, n * S - inset), 0, 90, fill=g2, width=th)
    d.line((n * S - inset - r - L, n * S - inset, n * S - inset - r, n * S - inset), fill=g2, width=th)
    d.line((n * S - inset, n * S - inset - r - L, n * S - inset, n * S - inset - r), fill=g2, width=th)
    finish(cv, "panel_bg", n, n, border=40)

def make_row():
    n = 96; cv = canvas(n, n)
    put_round(cv, (0, 0, n * S, n * S), 18 * S,
              [(0, (46, 24, 27, 242)), (0.45, (32, 16, 19, 242)), (1, (19, 11, 13, 242))],
              border=[(0, (170, 78, 66, 235)), (0.45, (132, 46, 44, 225)), (1, (76, 22, 28, 215))], bw=1.6,
              inner=[(0, (252, 216, 160, 60)), (1, (130, 74, 60, 38))], iw=0.9, inset=4)
    finish(cv, "row_bg", n, n, border=28)

def make_button_gold():
    n = 160; cv = canvas(n, 96)
    put_round(cv, (0, 0, n * S, 96 * S), 22 * S,
              [(0, (255, 244, 208, 255)), (0.25, (248, 216, 158, 255)), (0.62, (232, 184, 118, 255)), (1, (190, 132, 72, 255))],
              border=[(0, (255, 252, 232, 255)), (0.5, (255, 228, 170, 255)), (1, (140, 88, 42, 255))], bw=2.0,
              glow=((255, 190, 98), 70, 2.4, 4))
    # top gloss + lower inner shadow
    overlay_rrect(cv, (7, 4, n - 7, 38), 18, (255, 255, 255, 42))
    overlay_rrect(cv, (8, 72, n - 8, 91), 14, (120, 66, 24, 40))
    finish(cv, "btn_gold", n, 96, border=38)

def make_button_dark():
    n = 160; cv = canvas(n, 88)
    put_round(cv, (0, 0, n * S, 88 * S), 20 * S,
              [(0, (48, 26, 29, 250)), (0.55, (29, 15, 18, 250)), (1, (16, 9, 11, 250))],
              border=[(0, (226, 170, 112, 240)), (0.5, (164, 98, 66, 230)), (1, (94, 46, 38, 225))], bw=1.7,
              glow=((255, 80, 60), 32, 1.6, 3))
    finish(cv, "btn_dark", n, 88, border=34)

def make_button_red():
    n = 120; cv = canvas(n, 64)
    put_round(cv, (0, 0, n * S, 64 * S), 14 * S,
              [(0, (132, 32, 32, 248)), (0.55, (92, 16, 22, 248)), (1, (54, 10, 16, 248))],
              border=[(0, (236, 106, 84, 245)), (0.5, (176, 58, 50, 235)), (1, (104, 24, 32, 225))], bw=1.6,
              glow=((255, 60, 60), 30, 1.4, 3))
    finish(cv, "btn_red", n, 64, border=24)

def make_tabs():
    for on in (True, False):
        w, h = 136, 68; cv = canvas(w, h)
        if on:
            put_round(cv, (0, 0, w * S, h * S), 16 * S,
                      [(0, (255, 243, 204, 255)), (0.3, (247, 212, 150, 255)), (0.7, (230, 180, 112, 255)), (1, (196, 136, 74, 255))],
                      border=[(0, (255, 252, 228, 255)), (1, (150, 94, 46, 255))], bw=1.8,
                      glow=((255, 190, 98), 64, 2.0, 3))
            overlay_rrect(cv, (6, 4, w - 6, 30), 12, (255, 255, 255, 40))
        else:
            put_round(cv, (0, 0, w * S, h * S), 16 * S,
                      [(0, (46, 24, 27, 248)), (0.5, (28, 15, 18, 248)), (1, (17, 10, 12, 248))],
                      border=[(0, (164, 66, 58, 230)), (0.5, (114, 40, 42, 220)), (1, (70, 24, 30, 210))], bw=1.6,
                      inner=[(0, (250, 214, 156, 70)), (1, (120, 70, 58, 38))], iw=0.9, inset=4)
        finish(cv, "tab_on" if on else "tab_off", w, h, border=24)

def make_chips():
    for on in (True, False):
        w, h = 116, 76; cv = canvas(w, h)
        if on:
            put_round(cv, (0, 0, w * S, h * S), 14 * S,
                      [(0, (255, 242, 202, 255)), (0.32, (247, 210, 148, 255)), (0.72, (228, 176, 110, 255)), (1, (192, 132, 72, 255))],
                      border=[(0, (255, 252, 228, 255)), (1, (146, 92, 46, 255))], bw=1.8,
                      glow=((255, 190, 98), 56, 1.8, 3))
            overlay_rrect(cv, (6, 4, w - 6, 32), 10, (255, 255, 255, 36))
        else:
            put_round(cv, (0, 0, w * S, h * S), 14 * S,
                      [(0, (45, 24, 27, 246)), (0.5, (28, 15, 18, 246)), (1, (17, 10, 12, 246))],
                      border=[(0, (166, 78, 66, 225)), (0.5, (122, 44, 44, 215)), (1, (74, 24, 30, 205))], bw=1.6)
        finish(cv, "chip_on" if on else "chip_off", w, h, border=24)


def make_value_box():
    w, h = 128, 64; cv = canvas(w, h)
    put_round(cv, (0, 0, w * S, h * S), 14 * S,
              [(0, (44, 24, 27, 246)), (0.5, (29, 15, 18, 246)), (1, (17, 10, 12, 246))],
              border=[(0, (228, 166, 108, 240)), (0.5, (172, 102, 68, 230)), (1, (98, 48, 40, 220))], bw=1.6)
    finish(cv, "value_box", w, h, border=20)

def make_toggles():
    w, h = 104, 52
    # ON
    cv = canvas(w, h)
    put_round(cv, (0, 0, w * S, h * S), h * S / 2,
              [(0, (206, 48, 54, 255)), (0.5, (150, 22, 30, 255)), (1, (92, 10, 20, 255))],
              border=[(0, (255, 168, 150, 255)), (0.5, (222, 90, 78, 240)), (1, (116, 28, 34, 230))], bw=2.0,
              glow=((255, 60, 60), 48, 1.6, 3))
    d = ImageDraw.Draw(cv)
    cx = 75 * S; cy = 26 * S; r = 19 * S
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(40, 14, 12, 220))
    for k in range(int(r), 0, -1):
        t = k / r
        col = (int(255 - 60 * (1 - t)), int(232 - 100 * (1 - t)), int(184 - 108 * (1 - t)), 255)
        d.ellipse((cx - k, cy - k, cx + k, cy + k), fill=col)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 240, 206, 230), width=int(1.4 * S))
    hl = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    ImageDraw.Draw(hl).ellipse((cx - r * 0.55, cy - r * 0.6, cx + r * 0.15, cy - r * 0.1), fill=(255, 255, 255, 90))
    cv.alpha_composite(hl)
    finish(cv, "toggle_on", w, h)
    # OFF
    cv = canvas(w, h)
    put_round(cv, (0, 0, w * S, h * S), h * S / 2,
              [(0, (58, 46, 48, 250)), (0.5, (38, 30, 33, 250)), (1, (24, 18, 20, 250))],
              border=[(0, (158, 132, 124, 235)), (0.5, (106, 84, 82, 225)), (1, (62, 46, 48, 215))], bw=1.7)
    d = ImageDraw.Draw(cv)
    cx = 29 * S; cy = 26 * S; r = 19 * S
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(26, 18, 18, 220))
    for k in range(int(r), 0, -1):
        t = k / r
        col = (int(250 - 86 * (1 - t)), int(244 - 92 * (1 - t)), int(236 - 92 * (1 - t)), 255)
        d.ellipse((cx - k, cy - k, cx + k, cy + k), fill=col)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(240, 226, 216, 230), width=int(1.4 * S))
    hl = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    ImageDraw.Draw(hl).ellipse((cx - r * 0.55, cy - r * 0.6, cx + r * 0.15, cy - r * 0.1), fill=(255, 255, 255, 100))
    cv.alpha_composite(hl)
    finish(cv, "toggle_off", w, h)

def star_points(cx, cy, r1, r2, n=5):
    pts = []
    for i in range(n * 2):
        a = -math.pi / 2 + i * math.pi / n
        r = r1 if i % 2 == 0 else r2
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts

def make_icons():
    # star badge 96x96
    n = 96; cv = canvas(n, n)
    put_round(cv, (4 * S, 4 * S, (n - 4) * S, (n - 4) * S), 20 * S,
              [(0, (66, 28, 30, 250)), (0.6, (36, 16, 19, 250)), (1, (20, 10, 12, 250))],
              border=[(0, (234, 154, 104, 245)), (1, (132, 52, 42, 225))], bw=1.8,
              glow=((255, 80, 60), 30, 1.4, 3))
    d = ImageDraw.Draw(cv)
    cx = cy = n * S / 2
    pts = star_points(cx, cy, 27 * S, 12 * S)
    d.polygon(pts, fill=(228, 176, 104, 255))
    pts2 = star_points(cx, cy - 1.6 * S, 24 * S, 10 * S)
    d.polygon(pts2, fill=(255, 232, 180, 255))
    pts3 = star_points(cx - 0.5 * S, cy - 2.5 * S, 17 * S, 7 * S)
    d.polygon(pts3, fill=(246, 202, 134, 255))
    finish(cv, "star_badge", n, n)

    # back arrow 80x80 transparent
    w = h = 80; cv = canvas(w, h)
    d = ImageDraw.Draw(cv)
    # shadow
    d.line([(48 * S, 18 * S), (27 * S, 40 * S), (48 * S, 62 * S)], fill=(20, 8, 8, 170), width=int(8 * S), joint="curve")
    d.line([(46 * S, 16 * S), (25 * S, 40 * S), (46 * S, 64 * S)], fill=(255, 226, 180, 255), width=int(6 * S), joint="curve")
    d.line([(45 * S, 18 * S), (28 * S, 40 * S), (45 * S, 60 * S)], fill=(255, 248, 226, 255), width=int(2.5 * S), joint="curve")
    finish(cv, "back_arrow", w, h)

    # tag dijiuwang 110x34 and normal
    for name, on in (("tag_nine", True), ("tag_normal", False)):
        w, h = 110, 34; cv = canvas(w, h)
        if on:
            put_round(cv, (0, 2 * S, w * S, (h - 2) * S), 12 * S,
                      [(0, (144, 34, 34, 250)), (0.5, (104, 18, 24, 250)), (1, (62, 8, 14, 250))],
                      border=[(0, (255, 190, 140, 250)), (0.5, (226, 132, 86, 240)), (1, (140, 60, 44, 230))], bw=1.5,
                      glow=((255, 70, 60), 34, 1.2, 2))
            d = ImageDraw.Draw(cv)
            # left tiny diamond
            cx = 18 * S; cy = h * S / 2; r = 6 * S
            d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=(255, 220, 160, 255))
        else:
            put_round(cv, (0, 2 * S, w * S, (h - 2) * S), 12 * S,
                      [(0, (48, 28, 30, 240)), (1, (24, 14, 16, 240))],
                      border=[(0, (150, 100, 80, 220)), (1, (86, 52, 44, 210))], bw=1.3)
        finish(cv, name, w, h)

make_bg()
make_topbar()
make_panel()
make_row()
make_button_gold()
make_button_dark()
make_button_red()
make_tabs()
make_chips()
make_value_box()
make_toggles()
make_icons()
json.dump({"ids": IDS}, open(IDS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("settings assets:", sorted(IDS.keys()))
