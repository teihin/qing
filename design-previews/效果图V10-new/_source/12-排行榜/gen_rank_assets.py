# -*- coding: utf-8 -*-
import os, json, uuid, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/12-排行榜")
SET = os.path.join(ROOT, "assets/V10/11-游戏设置/settings")
OUT = os.path.join(ROOT, "assets/V10/12-排行榜/rank")
os.makedirs(OUT, exist_ok=True)
IDS_PATH = os.path.join(SRC, "rank_ids.json")
IDS = {"ids": {}}
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261216aa01")
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
S = 3

def det_uuid(name, kind):
    return str(uuid.uuid5(NS, "v10-rank/%s/%s" % (kind, name)))

def save_asset(name, img, border=(0, 0, 0, 0)):
    if isinstance(border, int):
        border = (border, border, border, border)
    t, b, l, r = border
    w, h = img.size
    img.save(os.path.join(OUT, name + ".png"))
    info = {"uuid": det_uuid(name, "tex"), "sf": det_uuid(name, "sf"), "w": w, "h": h, "border": [t, b, l, r]}
    IDS["ids"][name] = info
    meta = {"ver": "2.3.7", "uuid": info["uuid"], "importer": "texture", "type": "sprite",
            "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
            "genMipmaps": False, "packable": False, "width": w, "height": h, "platformSettings": {},
            "subMetas": {name: {"ver": "1.0.6", "uuid": info["sf"], "importer": "sprite-frame",
                                "rawTextureUuid": info["uuid"], "trimType": "none", "trimThreshold": 1,
                                "rotated": False, "offsetX": 0, "offsetY": 0, "trimX": 0, "trimY": 0,
                                "width": w, "height": h, "rawWidth": w, "rawHeight": h,
                                "borderTop": t, "borderBottom": b, "borderLeft": l, "borderRight": r,
                                "subMetas": {}}}}
    json.dump(meta, open(os.path.join(OUT, name + ".png.meta"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def copy_from_settings(name):
    src = os.path.join(SET, name + ".png")
    meta = json.load(open(src + ".meta", encoding="utf-8"))
    sub = list(meta["subMetas"].values())[0]
    img = Image.open(src).convert("RGBA")
    save_asset(name, img, (sub.get("borderTop", 0), sub.get("borderBottom", 0), sub.get("borderLeft", 0), sub.get("borderRight", 0)))

def vgrad(w, h, stops):
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    ys = np.linspace(0, 1, h)
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]; t1, c1 = stops[i + 1]
        m = (ys >= t0) & (ys <= t1)
        k = (ys[m] - t0) / max(1e-6, t1 - t0)
        for ch in range(4):
            v0 = c0[ch] if ch < len(c0) else 255; v1 = c1[ch] if ch < len(c1) else 255
            arr[m, :, ch] = (v0 + (v1 - v0) * k)[:, None]
    return Image.fromarray(arr, "RGBA")

def rrect_mask(w, h, r):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), int(r), fill=255)
    return m

def make_row_card(name, top, bottom, glow, border_cols, right_tint):
    w, h = 128 * S, 96 * S
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = yy / (h - 1)
    arr = np.zeros((h, w, 4), dtype=np.float32)
    for i in range(3):
        arr[..., i] = top[i] + (bottom[i] - top[i]) * t
    arr[..., 3] = 255
    # right tint
    k = np.clip((xx / (w - 1) - 0.25) / 0.75, 0, 1) ** 1.5
    for i in range(3):
        arr[..., i] = arr[..., i] * (1 - k * right_tint[3]) + right_tint[i] * k * right_tint[3]
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    # outer glow
    pad = 12 * S
    glow_layer = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(glow_layer).rounded_rectangle((pad, pad, pad + w - 1, pad + h - 1), 24 * S,
                                                 outline=(glow[0], glow[1], glow[2], 170), width=2 * S)
    cv = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cv.alpha_composite(glow_layer.filter(ImageFilter.GaussianBlur(5 * S)), (-pad, -pad))
    mask = rrect_mask(w, h, 24 * S)
    cv.paste(base, (0, 0), mask)
    # gloss top
    gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle((10 * S, 4 * S, w - 10 * S, int(h * 0.42)), 18 * S, fill=(255, 255, 255, 26))
    gl.putalpha(Image.composite(gl.split()[3], Image.new("L", (w, h), 0), mask))
    cv.alpha_composite(gl)
    # border
    bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(bm).rounded_rectangle((1 * S, 1 * S, w - 1 - 1 * S, h - 1 - 1 * S), 23 * S, outline=255, width=2 * S)
    grad = vgrad(w, h, [(0, border_cols[0]), (0.5, border_cols[1]), (1, border_cols[2])])
    bd.paste(grad, (0, 0), bm)
    cv.alpha_composite(bd)
    # inner hairline
    ih = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).rounded_rectangle((6 * S, 6 * S, w - 1 - 6 * S, h - 1 - 6 * S), 19 * S, outline=255, width=1 * S)
    ih.paste(Image.new("RGBA", (w, h), (255, 255, 255, 16)), (0, 0), im)
    cv.alpha_composite(ih)
    out = cv.resize((128, 96), Image.LANCZOS)
    save_asset(name, out, (26, 26, 26, 26))

def make_row_normal():
    w, h = 96 * S, 96 * S
    cv = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    # subtle dark fill
    m = rrect_mask(w, h, 14 * S)
    cv.paste(Image.new("RGBA", (w, h), (18, 11, 13, 70)), (0, 0), m)
    # bottom divider gradient
    line = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(line)
    y = h - 5 * S
    for x in range(8 * S, w - 8 * S):
        k = 1.0 - abs((x - w / 2) / (w / 2)) ** 1.2
        a = int(150 * max(0.0, k))
        ld.line([(x, y), (x, y + 1 * S)], fill=(176, 112, 62, a))
    cv.alpha_composite(line)
    save_asset("rank_row_normal", cv.resize((96, 96), Image.LANCZOS), (16, 16, 16, 16))

def make_divider():
    w, h = 560, 2
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    xs = np.linspace(0, 1, w)
    a = np.clip(1.0 - np.abs(xs - 0.5) * 2.0, 0, 1) ** 0.8
    arr[:, :, 0] = 232; arr[:, :, 1] = 190; arr[:, :, 2] = 128
    arr[:, :, 3] = (a * 170).astype(np.uint8)
    save_asset("divider_gold", Image.fromarray(arr, "RGBA"))

def make_vline():
    w, h = 4, 40
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    ys = np.linspace(0, 1, h)
    a = np.clip(1.0 - np.abs(ys - 0.5) * 2.0, 0, 1) ** 0.7
    arr[:, :, 0] = 226; arr[:, :, 1] = 180; arr[:, :, 2] = 120
    arr[:, :, 3] = (a[:, None] * 120).astype(np.uint8)
    save_asset("vline", Image.fromarray(arr, "RGBA"))

def make_avatar_ring():
    size = 96 * S
    cv = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    c = size / 2.0
    # outer glow
    g = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse((c - 43 * S, c - 43 * S, c + 43 * S, c + 43 * S), outline=(255, 160, 80, 150), width=4 * S)
    cv.alpha_composite(g.filter(ImageFilter.GaussianBlur(4 * S)))
    # ring gradient
    ring = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    grad = vgrad(size, size, [(0, (255, 236, 184, 255)), (0.5, (232, 160, 82, 255)), (1, (140, 70, 34, 255))])
    m = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(m)
    d.ellipse((c - 42 * S, c - 42 * S, c + 42 * S, c + 42 * S), fill=255)
    d.ellipse((c - 37.5 * S, c - 37.5 * S, c + 37.5 * S, c + 37.5 * S), fill=0)
    ring.paste(grad, (0, 0), m)
    cv.alpha_composite(ring)
    # inner dark edge
    d2 = ImageDraw.Draw(cv)
    d2.ellipse((c - 36.5 * S, c - 36.5 * S, c + 36.5 * S, c + 36.5 * S), outline=(30, 14, 14, 220), width=int(1.5 * S))
    save_asset("rank_avatar_ring", cv.resize((96, 96), Image.LANCZOS))

def make_medal(rank, cols):
    # cols: light, mid, dark, deep
    W = 104 * S
    cv = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    cx = W / 2.0
    # glow
    gl = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse((cx - 34 * S, 38 * S, cx + 34 * S, 96 * S), fill=(cols[1][0], cols[1][1], cols[1][2], 110))
    cv.alpha_composite(gl.filter(ImageFilter.GaussianBlur(5 * S)))
    grad = vgrad(W, W, [(0, cols[0]), (0.45, cols[1]), (0.75, cols[2]), (1, cols[3])])
    # crown shape
    crown_pts = [(cx - 25 * S, 30 * S), (cx - 30 * S, 10 * S), (cx - 13 * S, 21 * S), (cx, 6 * S),
                 (cx + 13 * S, 21 * S), (cx + 30 * S, 10 * S), (cx + 25 * S, 30 * S)]
    cm = Image.new("L", (W, W), 0)
    ImageDraw.Draw(cm).polygon(crown_pts, fill=255)
    cm = Image.composite(cm, Image.new("L", (W, W), 0), Image.new("L", (W, W), 255))
    # badge circle (and shield-ish bottom point)
    bm = Image.new("L", (W, W), 0)
    bd = ImageDraw.Draw(bm)
    bd.ellipse((cx - 31 * S, 31 * S, cx + 31 * S, 93 * S), fill=255)
    bd.polygon([(cx - 30 * S, 72 * S), (cx, 103 * S), (cx + 30 * S, 72 * S)], fill=255)
    # combine crown + badge
    mask = Image.new("L", (W, W), 0)
    mask.paste(cm, (0, 0))
    mask.paste(bm, (0, 0), bm)
    cv.paste(grad, (0, 0), mask)
    # dark edge
    edge = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ed = ImageDraw.Draw(edge)
    ed.ellipse((cx - 31 * S, 31 * S, cx + 31 * S, 93 * S), outline=(44, 24, 12, 180), width=2 * S)
    ed.polygon([(cx - 30 * S, 72 * S), (cx, 103 * S), (cx + 30 * S, 72 * S)], outline=(44, 24, 12, 180))
    cv.alpha_composite(edge)
    # inner ring
    ir = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ImageDraw.Draw(ir).ellipse((cx - 25 * S, 37 * S, cx + 25 * S, 87 * S), outline=(255, 250, 225, 150), width=int(1.6 * S))
    cv.alpha_composite(ir)
    # crown balls
    dr = ImageDraw.Draw(cv)
    for (bx, by, r) in [(cx - 31 * S, 8 * S, 4 * S), (cx, 3 * S, 4.5 * S), (cx + 31 * S, 8 * S, 4 * S)]:
        dr.ellipse((bx - r, by - r, bx + r, by + r), fill=cols[0], outline=(60, 34, 14, 200))
    # number
    f = ImageFont.truetype(FONT_BOLD, int(40 * S))
    txt = str(rank)
    bb = dr.textbbox((0, 0), txt, font=f)
    tx = cx - (bb[2] - bb[0]) / 2 - bb[0]
    ty = 62 * S - (bb[3] - bb[1]) / 2 - bb[1]
    dr.text((tx + 1.5 * S, ty + 2 * S), txt, font=f, fill=(20, 10, 8, 200))
    dr.text((tx, ty), txt, font=f, fill=(255, 250, 236, 255))
    out = cv.resize((104, 104), Image.LANCZOS)
    save_asset("rank_medal_%d" % rank, out)

def main():
    for n in ["bg_settings", "topbar_bg", "panel_bg", "tab_on", "tab_off", "back_arrow", "btn_gold"]:
        copy_from_settings(n)
    os.rename(os.path.join(OUT, "bg_settings.png"), os.path.join(OUT, "bg_rank.png"))
    os.rename(os.path.join(OUT, "bg_settings.png.meta"), os.path.join(OUT, "bg_rank.png.meta"))
    IDS["ids"]["bg_rank"] = IDS["ids"].pop("bg_settings")
    # fix meta internal name/uuid for bg_rank
    save_asset("bg_rank", Image.open(os.path.join(OUT, "bg_rank.png")).convert("RGBA"))
    os.remove(os.path.join(OUT, "bg_settings.png.meta")) if os.path.exists(os.path.join(OUT, "bg_settings.png.meta")) else None
    for old, new in [("topbar_bg", "topbar_rank")]:
        save_asset(new, Image.open(os.path.join(OUT, old + ".png")).convert("RGBA"))
        os.remove(os.path.join(OUT, old + ".png")); os.remove(os.path.join(OUT, old + ".png.meta"))
        IDS["ids"].pop(old, None)
    make_divider(); make_vline(); make_row_normal(); make_avatar_ring()
    make_row_card("rank_row_gold", (120, 76, 34), (52, 24, 16), (255, 170, 70),
                  [(255, 240, 190, 255), (246, 186, 90, 255), (170, 88, 40, 255)], (150, 38, 28, 0.55))
    make_row_card("rank_row_silver", (112, 118, 128), (46, 49, 56), (190, 205, 220),
                  [(245, 248, 255, 255), (190, 200, 214, 255), (100, 108, 122, 255)], (92, 100, 116, 0.32))
    make_row_card("rank_row_bronze", (126, 76, 46), (50, 28, 20), (235, 130, 80),
                  [(255, 214, 170, 255), (214, 136, 84, 255), (120, 62, 36, 255)], (112, 46, 28, 0.42))
    make_medal(1, [(255, 244, 190, 255), (244, 178, 64, 255), (176, 100, 32, 255), (92, 48, 16, 255)])
    make_medal(2, [(255, 255, 255, 255), (198, 208, 220, 255), (120, 130, 146, 255), (62, 68, 80, 255)])
    make_medal(3, [(255, 220, 180, 255), (210, 132, 80, 255), (140, 76, 42, 255), (70, 34, 18, 255)])
    json.dump(IDS, open(IDS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("assets:", sorted(IDS["ids"].keys()))

if __name__ == "__main__":
    main()
