# -*- coding: utf-8 -*-
import os, json, uuid, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/13-牌局菜单")
OUT = os.path.join(ROOT, "assets/V10/13-牌局菜单/menu")
os.makedirs(OUT, exist_ok=True)
IDS_PATH = os.path.join(SRC, "menu_ids.json")
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261216cc01")
EFFECT = "/Volumes/SSD/qing/design-previews/效果图V10-new/13-牌局菜单/01-牌局菜单.png"
DISSOLVE = "/tmp/menu_dissolve.png"
IDS = {"ids": {}}

def det_uuid(name, kind):
    return str(uuid.uuid5(NS, "v10-menu/%s/%s" % (kind, name)))

def save_asset(name, img):
    w, h = img.size
    img.save(os.path.join(OUT, name + ".png"))
    info = {"uuid": det_uuid(name, "tex"), "sf": det_uuid(name, "sf"), "w": w, "h": h, "border": [0, 0, 0, 0]}
    IDS["ids"][name] = info
    meta = {"ver": "2.3.7", "uuid": info["uuid"], "importer": "texture", "type": "sprite",
            "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
            "genMipmaps": False, "packable": False, "width": w, "height": h, "platformSettings": {},
            "subMetas": {name: {"ver": "1.0.6", "uuid": info["sf"], "importer": "sprite-frame",
                                "rawTextureUuid": info["uuid"], "trimType": "none", "trimThreshold": 1,
                                "rotated": False, "offsetX": 0, "offsetY": 0, "trimX": 0, "trimY": 0,
                                "width": w, "height": h, "rawWidth": w, "rawHeight": h,
                                "borderTop": 0, "borderBottom": 0, "borderLeft": 0, "borderRight": 0,
                                "subMetas": {}}}}
    json.dump(meta, open(os.path.join(OUT, name + ".png.meta"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

# ===== panels =====
src = Image.open("/tmp/menu_v3.png").convert("RGBA")
F = 1043 / 750.0
def sc_box(x0, y0, x1, y1):
    return (int(round(x0 * F)), int(round(y0 * F)), int(round(x1 * F)), int(round(y1 * F)))

hx0, hy0, hx1, hy1 = sc_box(30, 215, 720, 397)
header = src.crop((hx0, hy0, hx1, hy1))
print("header src", header.size)

def make_panel(W, H):
    arr = np.zeros((H, W, 3), dtype=np.float32)
    ys = np.linspace(0, 1, H)[:, None]
    xs = np.linspace(0, 1, W)[None, :]
    top = np.array([26, 13, 16]); mid = np.array([15, 7, 10]); bot = np.array([32, 12, 16])
    t = np.clip(ys / 0.55, 0, 1); t2 = np.clip((ys - 0.55) / 0.45, 0, 1)
    for i in range(3):
        c_top = top[i] + (mid[i] - top[i]) * t
        arr[:, :, i] = c_top + (bot[i] - mid[i]) * t2
    gx = np.exp(-((xs - 0.5) / 0.42) ** 2)
    gy = np.exp(-((ys - 0.25) / 0.35) ** 2)
    for i, c in enumerate([52, 18, 22]):
        arr[:, :, i] += gx * gy * c * 0.55
    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    rgba[:, :, :3] = np.clip(arr, 0, 255).astype(np.uint8); rgba[:, :, 3] = 255
    img = Image.fromarray(rgba, "RGBA")
    ch = 16
    poly = [(ch, 0), (W - 1 - ch, 0), (W - 1, ch), (W - 1, H - 1 - ch), (W - 1 - ch, H - 1), (ch, H - 1), (0, H - 1 - ch), (0, ch)]
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(poly, fill=255)
    img.putalpha(mask)
    glow = Image.new("RGBA", (W + 60, H + 60), (0, 0, 0, 0))
    ImageDraw.Draw(glow).line([(x + 30, y + 30) for x, y in poly + [poly[0]]], fill=(232, 48, 52, 150), width=5)
    glow = glow.filter(ImageFilter.GaussianBlur(14))
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g.alpha_composite(glow, (-30, -30)); canvas.alpha_composite(g)
    canvas.alpha_composite(img)
    bd = Image.new("RGBA", (W, H), (0, 0, 0, 0)); bdraw = ImageDraw.Draw(bd)
    bdraw.line(poly + [poly[0]], fill=(242, 176, 116, 255), width=3)
    inner = [(ch + 3, 4), (W - 1 - ch - 3, 4), (W - 5, ch + 3), (W - 5, H - 1 - ch - 3), (W - 1 - ch - 3, H - 5), (ch + 3, H - 5), (4, H - 1 - ch - 3), (4, ch + 3)]
    bdraw.line(inner + [inner[0]], fill=(120, 36, 34, 230), width=2)
    for yy, alpha in [(0, 230), (H - 1, 230)]:
        seg = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(seg)
        for x in range(int(W * 0.28), int(W * 0.72)):
            k = 1 - abs((x - W / 2) / (W * 0.22))
            a = int(alpha * max(0, k) ** 1.4)
            sd.line([(x, yy), (x, yy + 1)], fill=(255, 90, 84, a))
        bd.alpha_composite(seg.filter(ImageFilter.GaussianBlur(0.8)))
    canvas.alpha_composite(bd)
    hw = 686; hh = int(round(header.size[1] * hw / header.size[0]))
    canvas.alpha_composite(header.resize((hw, hh), Image.LANCZOS), (0, 0))
    return canvas

PANEL_W = 686
PANEL_H4 = 1001
PANEL_H5 = 1197
save_asset("menu_panel_4", make_panel(PANEL_W, PANEL_H4))
save_asset("menu_panel_5", make_panel(PANEL_W, PANEL_H5))

# ===== buttons =====
# boxes measured on 750 effect image: col x 65/384 w300, row y 397,593,789,985 h184
BOXES = [(65, 397, 365, 581), (384, 397, 684, 581),
         (65, 593, 365, 777), (384, 593, 684, 777),
         (65, 789, 365, 973), (384, 789, 684, 973),
         (65, 985, 365, 1169), (384, 985, 684, 1169)]
NAMES = ["btn_stand", "btn_buyin", "btn_seat", "btn_handrank", "btn_settings", "btn_contact", "btn_exchange", "btn_exit"]
ORDER = [0, 1, 2, 3, 4, 5, 6, 7]
for name, bi in zip(NAMES, ORDER):
    b = tuple(int(round(v * F)) for v in BOXES[bi])
    c = src.crop(b)
    save_asset(name, c)
    print(name, c.size)

# dissolve button (from edited effect)
dis = Image.open(DISSOLVE).convert("RGBA")
print("dissolve src size", dis.size)
FD = dis.size[0] / 750.0
b = tuple(int(round(v * FD)) for v in BOXES[7])
save_asset("btn_dissolve", dis.crop(b))

json.dump(IDS, open(IDS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("saved ids", len(IDS["ids"]), "panel", PANEL_W, PANEL_H4, PANEL_H5)
