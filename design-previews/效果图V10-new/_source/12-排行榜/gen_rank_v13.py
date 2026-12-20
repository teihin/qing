# -*- coding: utf-8 -*-
"""排行榜 V13 新美术切图生成：基于最新效果图（849x1851）拆切、去字、补底，并保留旧 UUID。"""
import os, json, uuid
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/12-排行榜")
OUT = os.path.join(ROOT, "assets/V10/12-排行榜/rank")
PREV = os.path.join(ROOT, "design-previews/效果图V10-new/12-排行榜-V13")
REF = "/var/folders/4h/8yrqskrn1gb07vhmr3lnxhhm0000gn/T/telegram-cloud-document-2-5278479566577381660.jpg"
IDS_OLD = json.load(open(os.path.join(SRC, "rank_ids.json"), encoding="utf-8"))["ids"]
IDS = {"ids": {}}
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261216aa01")
S = 4

def det_uuid(name, kind):
    if name in IDS_OLD:
        return IDS_OLD[name]["uuid" if kind == "tex" else kind]
    return str(uuid.uuid5(NS, "v10-rank-v13/%s/%s" % (kind, name)))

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

# ---------- helpers ----------
def poly_surface(img, box, valid, deg=2):
    """Fit smooth polynomial surface over box=(x0,y0,x1,y1) using valid pixels; return full-size prediction."""
    H, W = img.shape[:2]
    x0, y0, x1, y1 = box
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    xc = (xx - x0) / max(1, x1 - x0)
    yc = (yy - y0) / max(1, y1 - y0)
    if deg == 2:
        feats = [np.ones_like(xc), xc, yc, xc*xc, xc*yc, yc*yc]
    else:
        feats = [np.ones_like(xc), xc, yc]
    F = np.stack(feats, axis=-1)
    region = (xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1) & valid
    A = F[region]
    pred = np.zeros_like(img)
    for c in range(img.shape[2]):
        coef, _, _, _ = np.linalg.lstsq(A, img[..., c][region], rcond=None)
        pred[..., c] = np.tensordot(F, coef, axes=([-1], [0]))
    return pred

def blend_fill(img, box, pred, feather=8, strength=1.0):
    H, W = img.shape[:2]
    x0, y0, x1, y1 = box
    w = np.zeros((H, W), np.float32)
    w[y0:y1, x0:x1] = strength
    if feather > 0:
        w = cv2.GaussianBlur(w, (0, 0), feather)
    out = img * (1 - w[..., None]) + pred * w[..., None]
    return np.clip(out, 0, 255)

def flat_fill(img, box, ring=18, feather=10):
    H, W = img.shape[:2]
    x0, y0, x1, y1 = box
    rx0, ry0, rx1, ry1 = max(0, x0-ring), max(0, y0-ring), min(W, x1+ring), min(H, y1+ring)
    m = np.zeros((H, W), bool)
    m[ry0:ry1, rx0:rx1] = True
    m[y0:y1, x0:x1] = False
    col = np.median(img[m], axis=0)
    return blend_fill(img, box, np.broadcast_to(col, img.shape).astype(np.float32), feather)

ref = np.array(Image.open(REF).convert("RGB")).astype(np.float32)

# ---------- topbar ----------
top = ref[0:150, 0:849]
Image.fromarray(top.astype(np.uint8)).resize((750, 132), Image.LANCZOS).save(os.path.join(OUT, "topbar_rank.png"))
# preserve existing uuid for topbar_rank by reusing save_asset structure
img_top = Image.open(os.path.join(OUT, "topbar_rank.png")).convert("RGBA")
save_asset("topbar_rank", img_top, (0, 0, 0, 0))

# ---------- info card (含 NG logo，右侧动态文字全部抹除) ----------
cx0, cy0, cx1, cy1 = 14, 143, 835, 379
card = ref[cy0:cy1, cx0:cx1].copy()
ch, cw = card.shape[:2]
mx = card.max(axis=2)
valid = (mx < 55)
valid[(175-cy0):(338-cy0), (48-cx0):(202-cx0)] = False
card = blend_fill(card, (0, 0, cw, ch), poly_surface(card, (30, 20, cw-22, ch-14), valid, 2), feather=0)
# 上面整块替换后重贴原图外缘/logo，避免破坏边框高光
orig_card = ref[cy0:cy1, cx0:cx1]
interior_mask = np.zeros((ch, cw), np.float32)
interior_mask[30:ch-24, 198:cw-30] = 1.0
interior_mask = cv2.GaussianBlur(interior_mask, (0, 0), 8)
card_final = orig_card * (1 - interior_mask[..., None]) + card * interior_mask[..., None]
# logo 与左下边框恢复
lg = np.zeros((ch, cw), np.float32); lg[(168-cy0):(340-cy0), (48-cx0):(205-cx0)] = 1.0
lg = cv2.GaussianBlur(lg, (0, 0), 6)
card_final = card_final * (1 - lg[..., None]) + orig_card * lg[..., None]
card_final = flat_fill(card_final, (0, ch-32, cw, ch), ring=12, feather=4) if False else card_final
Image.fromarray(np.clip(card_final, 0, 255).astype(np.uint8)).save(os.path.join(PREV, "card_clean.png"))
save_asset("rank_info_bg", Image.fromarray(np.clip(card_final, 0, 255).astype(np.uint8)), (0, 0, 0, 0))

# ---------- big table panel (抹掉表头文字/分隔线和空态文字) ----------
px0, py0, px1, py1 = 12, 498, 837, 1696
panel = ref[py0:py1, px0:px1].copy()
ph, pw = panel.shape[:2]
mx = panel.max(axis=2)
valid = np.zeros((ph, pw), bool)
valid[(512-py0):(606-py0), (28-px0):(820-px0)] = True
valid &= (mx < 60)
panel = blend_fill(panel, (42-px0, 524-py0, 804-px0, 592-py0), poly_surface(panel, (24-px0, 506-py0, 825-px0, 610-py0), valid, 2), feather=5)
# 空态文字 -> 平面同色填充
panel = flat_fill(panel, (303, 520, 530, 608), ring=24, feather=10)
panel = flat_fill(panel, (303, 520, 530, 608), ring=24, feather=6)
Image.fromarray(np.clip(panel, 0, 255).astype(np.uint8)).save(os.path.join(PREV, "panel_clean.png"))
# border: top 115 / bottom 170 / left 34 / right 34 (纹理像素)
save_asset("rank_table_bg", Image.fromarray(np.clip(panel, 0, 255).astype(np.uint8)), (115, 170, 34, 34))

# ---------- tier pills ----------
centers = [100.5, 267, 428, 590, 752]
y0, y1, bw = 405, 492, 167
boxes = []
for c in centers:
    bx0 = int(round(c - bw / 2)); boxes.append(ref[y0:y1, bx0:bx0+bw].copy())

def clean_pill(box, text_rect):
    a = box.copy(); h, w = a.shape[:2]
    mx = a.max(axis=2)
    valid = np.zeros((h, w), bool)
    valid[10:76, 24:145] = True
    valid &= (mx < 70)
    tx0, ty0, tx1, ty1 = text_rect
    fine = blend_fill(a, (0, 0, w, h), poly_surface(a, (18, 8, w-16, h-8), valid, 2), feather=0)
    mask = np.zeros((h, w), np.float32)
    mask[ty0:ty1, tx0:tx1] = 1.0
    mask = cv2.GaussianBlur(mask, (0, 0), 4)
    return a * (1 - mask[..., None]) + fine * mask[..., None]

# on base: 选中胶囊(1皮)，抹字框 (46,20)-(124,66)
on_base = clean_pill(boxes[0], (44, 18, 126, 68))
# off base: 未选中胶囊(2皮)
off_base = clean_pill(boxes[1], (46, 18, 124, 66))
Image.fromarray(np.clip(on_base, 0, 255).astype(np.uint8)).save(os.path.join(PREV, "tier_on_base.png"))
Image.fromarray(np.clip(off_base, 0, 255).astype(np.uint8)).save(os.path.join(PREV, "tier_off_base.png"))

def extract_text(box, rect, mode):
    x0, y0, x1, y1 = rect
    cut = box[y0:y1, x0:x1].astype(np.float32)
    if mode == "white":
        alpha = np.clip((cut.min(axis=2) - 120.0) / 110.0, 0, 1)
        col = np.clip(cut * 1.0, 0, 255)
    else:
        mx = cut.max(axis=2)
        alpha = np.clip((mx - 46.0) / 120.0, 0, 1)
        # 保持暖金色，提升纯色纯度
        col = np.stack([np.minimum(255, cut[...,0]*1.05+12), np.minimum(255, cut[...,1]*1.02+8), np.minimum(255, cut[...,2]*0.98+4)], axis=-1)
    rgba = np.dstack([col, alpha * 255.0]).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")

def composite_pill(base, text_rgba, target_color=None, shadow=True):
    h, w = base.shape[:2]
    canvas = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")
    tx = text_rgba
    if target_color is not None:
        arr = np.array(tx).astype(np.float32)
        a = arr[..., 3:4] / 255.0
        # 渐变：上浅下暖
        hh, ww = arr.shape[:2]
        grad = np.zeros((hh, ww, 3), np.float32)
        for i in range(3):
            grad[..., i] = target_color[0][i] + (target_color[1][i] - target_color[0][i]) * (np.linspace(0, 1, hh)[:, None])
        arr[..., :3] = grad
        tx = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    # crops are 167x87; center text within pill center (83.5, 44.5)
    tw, th = tx.size
    px = int(round(83.5 - tw / 2)); py = int(round(44.5 - th / 2))
    if shadow:
        # 暗色描边/投影
        a = np.array(tx.split()[3])
        dil = cv2.dilate(a, np.ones((3, 3), np.uint8), iterations=1)
        blur = cv2.GaussianBlur(dil, (0, 0), 1.0)
        sh = Image.fromarray(np.dstack([np.full_like(a, 25), np.full_like(a, 8), np.full_like(a, 12), np.clip(blur*0.85, 0, 255).astype(np.uint8)]), "RGBA")
        canvas.alpha_composite(sh, (px, py + 1))
    canvas.alpha_composite(tx, (px, py))
    return canvas

# 文字源
tier_rects = [(44, 18, 126, 68), (46, 18, 124, 66), (46, 18, 124, 66), (40, 18, 128, 68), (40, 18, 128, 68)]
texts = [
    extract_text(boxes[0], tier_rects[0], "white"),
    extract_text(boxes[1], tier_rects[1], "gold"),
    extract_text(boxes[2], tier_rects[2], "gold"),
    extract_text(boxes[3], tier_rects[3], "gold"),
    extract_text(boxes[4], tier_rects[4], "gold"),
]
names = ["1皮", "2皮", "5皮", "10皮", "20皮"]
# 选中/未选中配色
on_col = ((255, 250, 240), (246, 232, 214))
off_col = ((249, 219, 156), (232, 188, 112))
tiles = []
for i, nm in enumerate(names):
    # exact crops for tier0 on, tier1..4 off
    if i == 0:
        on_img = composite_pill(on_base, texts[0].resize((int(82*1.0), int(50*1.0)), Image.LANCZOS) if False else texts[0], None, shadow=True)
        # 使用原始精切图保证 1:1
        on_img = Image.fromarray(boxes[0].astype(np.uint8))
    else:
        on_img = composite_pill(on_base, texts[i], on_col, shadow=True)
    if i == 0:
        off_img = composite_pill(off_base, texts[0], off_col, shadow=True)
    else:
        off_img = Image.fromarray(boxes[i].astype(np.uint8))
    on_big = on_img.resize((296, 154), Image.LANCZOS)
    off_big = off_img.resize((296, 154), Image.LANCZOS)
    save_asset(f"rank_tier{i+1}_on", on_big, (0, 0, 0, 0))
    save_asset(f"rank_tier{i+1}_off", off_big, (0, 0, 0, 0))
    tiles.append((off_big, on_big))

# ---------- 背景（纯黑微暗角） ----------
w, h = 750, 1624
yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
base = np.zeros((h, w, 3), np.float32)
base[..., 0] = 4; base[..., 1] = 3; base[..., 2] = 4
r = np.sqrt(((xx - w/2)/(w/2))**2 + ((yy - h/2)/(h/2))**2)
vign = np.clip(1.0 - 0.35 * (r ** 2), 0.7, 1.0)
base = np.clip(base * vign[..., None], 0, 255).astype(np.uint8)
save_asset("bg_rank", Image.fromarray(base, "RGB"), (0, 0, 0, 0))

# ---------- 榜切换小胶囊 tab_on / tab_off (保留 136x68, 九宫格 24) ----------
def rrect_mask(w, h, r):
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w-1, h-1), int(r), fill=255); return m

def make_board_tab(on):
    W, H = 136 * S, 68 * S
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pad = 4 * S
    box = (pad, pad, W - pad, H - pad)
    rad = int(H * 0.48)
    if on:
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle(box, rad, outline=(255, 40, 55, 230), width=3 * S)
        im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(3 * S)))
        arr = np.zeros((H, W, 4), np.float32)
        t = np.linspace(0, 1, H)[:, None]
        arr[..., 0] = 150 + (70 - 150) * t
        arr[..., 1] = 26 + (8 - 26) * t
        arr[..., 2] = 32 + (12 - 32) * t
        arr[..., 3] = 235
        fill = Image.fromarray(arr.astype(np.uint8), "RGBA")
        im.paste(fill, (0, 0), rrect_mask(W, H, rad))
        bd = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(bd).rounded_rectangle(box, rad, outline=(255, 150, 155, 255), width=2 * S)
        im.alpha_composite(bd)
    else:
        arr = np.zeros((H, W, 4), np.float32)
        t = np.linspace(0, 1, H)[:, None]
        arr[..., 0] = 28 + (14 - 28) * t
        arr[..., 1] = 18 + (10 - 18) * t
        arr[..., 2] = 20 + (12 - 20) * t
        arr[..., 3] = 225
        fill = Image.fromarray(arr.astype(np.uint8), "RGBA")
        im.paste(fill, (0, 0), rrect_mask(W, H, rad))
        bd = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(bd).rounded_rectangle(box, rad, outline=(132, 104, 88, 150), width=2 * S)
        im.alpha_composite(bd)
    return im.resize((136, 68), Image.LANCZOS)

save_asset("tab_on", make_board_tab(True), (24, 24, 24, 24))
save_asset("tab_off", make_board_tab(False), (24, 24, 24, 24))

# ---------- 榜单行 9-slice 卡片 ----------
def make_row_card(name, top, bottom, glow, border_cols, right_tint):
    w, h = 128 * S, 96 * S
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = yy / (h - 1)
    arr = np.zeros((h, w, 4), np.float32)
    for i in range(3):
        arr[..., i] = top[i] + (bottom[i] - top[i]) * t
    arr[..., 3] = 255
    k = np.clip((xx / (w - 1) - 0.30) / 0.70, 0, 1) ** 1.7
    for i in range(3):
        arr[..., i] = arr[..., i] * (1 - k * right_tint[3]) + right_tint[i] * k * right_tint[3]
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    rad = 15 * S
    # outer glow
    pad = 10 * S
    glow_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow_layer).rounded_rectangle((3*S, 3*S, w-3*S, h-3*S), rad, outline=(glow[0], glow[1], glow[2], 150), width=2*S)
    cv = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cv.alpha_composite(glow_layer.filter(ImageFilter.GaussianBlur(4 * S)))
    mask = rrect_mask(w, h, rad)
    cv.paste(base, (0, 0), mask)
    # top gloss
    gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle((8*S, 3*S, w-8*S, int(h*0.40)), 12*S, fill=(255, 255, 255, 18))
    gl.putalpha(Image.composite(gl.split()[3], Image.new("L", (w, h), 0), mask))
    cv.alpha_composite(gl)
    # border
    bm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(bm).rounded_rectangle((2*S, 2*S, w-2*S, h-2*S), rad, outline=255, width=2*S)
    grad = np.zeros((h, w, 4), np.float32)
    for x in range(3):
        grad[..., x] = border_cols[0][x] + (border_cols[1][x] - border_cols[0][x]) * (yy / (h-1))
    grad[..., 3] = 255
    bd = Image.fromarray(grad.astype(np.uint8), "RGBA")
    bimg = Image.new("RGBA", (w, h), (0, 0, 0, 0)); bimg.paste(bd, (0, 0), bm)
    cv.alpha_composite(bimg)
    return cv.resize((128, 96), Image.LANCZOS)

save_asset("rank_row_normal", make_row_card("rank_row_normal", (18, 11, 13), (10, 7, 8), (120, 54, 56), ((128, 76, 62), (96, 52, 46)), (70, 22, 24, 0.22)), (26, 26, 26, 26))
save_asset("rank_row_gold", make_row_card("rank_row_gold", (88, 52, 22), (28, 15, 10), (255, 196, 96), ((255, 220, 150), (190, 130, 60)), (170, 86, 24, 0.55)), (26, 26, 26, 26))
save_asset("rank_row_silver", make_row_card("rank_row_silver", (56, 60, 68), (20, 22, 27), (200, 214, 232), ((236, 240, 250), (140, 150, 168)), (112, 124, 146, 0.45)), (26, 26, 26, 26))
save_asset("rank_row_bronze", make_row_card("rank_row_bronze", (76, 44, 28), (25, 15, 11), (215, 138, 86), ((240, 184, 132), (150, 96, 62)), (140, 74, 42, 0.50)), (26, 26, 26, 26))

# ---------- 预览素材拼图 ----------
preview = Image.new("RGBA", (900, 720), (10, 8, 9, 255))
# tiers row
for i, (off, on) in enumerate(tiles):
    preview.alpha_composite(off.convert("RGBA"), (10 + (i % 3) * 300, 10 + (i // 3) * 170))
# 第二行 on tiles
for i, (off, on) in enumerate(tiles):
    preview.alpha_composite(on.convert("RGBA"), (10 + (i % 3) * 300, 350 + (i // 3) * 170))
# 行卡片
for i, n in enumerate(["rank_row_normal", "rank_row_gold", "rank_row_silver", "rank_row_bronze"]):
    im = Image.open(os.path.join(OUT, n + ".png"))
    preview.alpha_composite(im.convert("RGBA"), (700, 520 + i * 44)) if i < 4 else None
preview.save(os.path.join(PREV, "assets_sheet.png"))

json.dump(IDS, open(os.path.join(SRC, "rank_ids_v13.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("generated", len(IDS["ids"]), "assets")
for k, v in IDS["ids"].items():
    if k not in IDS_OLD: print(" new", k, v["sf"])
