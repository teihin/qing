# -*- coding: utf-8 -*-
"""NG POKER 桌面 LOGO 半透明印花效果：按参考图重绘干净 LOGO，并分别合成到 5 个桌面预览。"""
import os, json, uuid, cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Volumes/SSD/qing"
OUT = os.path.join(ROOT, "design-previews/效果图V10-new/53-桌面LOGO")
TEX_OUT = os.path.join(ROOT, "assets/resources/zuotype/logo")
os.makedirs(OUT, exist_ok=True)
os.makedirs(TEX_OUT, exist_ok=True)

# ---------- 1. 干净 LOGO 蒙版（参照提供图 1 的 NG 斜框 + POKER 胶囊标重绘，4x 绘制后降到 2x） ----------
def build_logo_mask():
    S = 4
    BW, BH = 600, 194
    W, H = BW * S, BH * S
    mask = np.zeros((H, W), np.uint8)

    def rr_thread(p0, p1, rad, thick):
        x0, y0 = [int(round(v * S)) for v in p0]
        x1, y1 = [int(round(v * S)) for v in p1]
        R = int(round(rad * S)); t = int(round(thick * S))
        cv2.line(mask, (x0 + R, y0), (x1 - R, y0), 255, t)
        cv2.line(mask, (x0 + R, y1), (x1 - R, y1), 255, t)
        cv2.line(mask, (x0, y0 + R), (x0, y1 - R), 255, t)
        cv2.line(mask, (x1, y0 + R), (x1, y1 - R), 255, t)
        for cx, cy, a0, a1 in [(x0 + R, y0 + R, 180, 270), (x1 - R, y0 + R, 270, 360),
                               (x0 + R, y1 - R, 90, 180), (x1 - R, y1 - R, 0, 90)]:
            cv2.ellipse(mask, (cx, cy), (R, R), 0, a0, a1, 255, t)

    rr_thread((10, 10), (590, 184), 86, 11)

    def rounded_poly(pts, thick):
        P = [(int(x * S), int(y * S)) for x, y in pts]; t = int(round(thick * S))
        for i in range(len(P)):
            a = P[i]; b = P[(i + 1) % len(P)]
            cv2.line(mask, a, b, 255, t)
            cv2.circle(mask, a, t // 2, 255, -1)

    rounded_poly([(50, 147), (66, 46), (281, 46), (265, 147)], 7.5)

    def text_glyph(text, path, size, tracking):
        f = ImageFont.truetype(path, int(size * S))
        layer = Image.new("L", (W, H), 0); ld = ImageDraw.Draw(layer)
        x = 30 * S; y = 30 * S
        for ch in text:
            ld.text((x, y), ch, font=f, fill=255, anchor="lt")
            x += ld.textlength(ch, font=f) + tracking * S
        a = np.array(layer); ys, xs = np.where(a > 0)
        return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]

    def paste_scaled(glyph, tw, th, center, shear=0.0):
        g = cv2.resize(glyph, (int(tw * S), int(th * S)), interpolation=cv2.INTER_AREA)
        gh, gw = g.shape
        if shear:
            pad = int(abs(shear) * gh + 4 * S)
            gm = np.zeros((gh, gw + 2 * pad), np.uint8); gm[:, pad:pad + gw] = g
            yc, xc = gh / 2, (gw + 2 * pad) / 2
            M = np.float32([[1, -shear, shear * yc], [0, 1, 0]])
            g = cv2.warpAffine(gm, M, (gm.shape[1], gh), flags=cv2.INTER_LINEAR)
        gh, gw = g.shape
        cx, cy = int(center[0] * S), int(center[1] * S)
        x0, y0 = cx - gw // 2, cy - gh // 2
        xs0, ys0 = max(0, x0), max(0, y0)
        xs1, ys1 = min(W, x0 + gw), min(H, y0 + gh)
        roi = mask[ys0:ys1, xs0:xs1]
        roi[:] = np.maximum(roi, g[ys0 - y0:ys1 - y0, xs0 - x0:xs1 - x0])

    ng = text_glyph("NG", "/System/Library/Fonts/Supplemental/Arial Black.ttf", 96, -6)
    paste_scaled(ng, 170, 64, (159, 96.5), shear=0.18)
    pk = text_glyph("POKER", "/System/Library/Fonts/Supplemental/Arial Black.ttf", 90, 4.0)
    paste_scaled(pk, 266, 64, (293 + 133, 96.5))
    out = cv2.resize(mask, (BW * 2, BH * 2), interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(out, (0, 0), 0.7)

# ---------- 2. 半透明印花/压印合成 ----------
def stamp(base, mask, center, target_w, *, dark_k, hi_k, tint, tint_k, hi_col=(1.0, 0.96, 0.86), grain_k=0.12):
    h, w = base.shape[:2]
    mh, mw = mask.shape
    th = int(round(target_w * mh / mw))
    m = cv2.resize(mask, (target_w, th), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    m = cv2.GaussianBlur(m, (0, 0), 0.6)
    cx, cy = center
    x0 = int(round(cx - target_w / 2)); y0 = int(round(cy - th / 2))

    a = np.zeros((h, w), np.float32)
    xx0, yy0 = max(0, x0), max(0, y0)
    xx1, yy1 = min(w, x0 + target_w), min(h, y0 + th)
    a[yy0:yy1, xx0:xx1] = m[yy0 - y0:yy1 - y0, xx0 - x0:xx1 - x0]

    # 表面纹理轻微影响着墨，像印在材质颗粒里
    b = base.astype(np.float32) / 255.0
    lum = b[:, :, 0] * 0.299 + b[:, :, 1] * 0.587 + b[:, :, 2] * 0.114
    local = cv2.GaussianBlur(lum, (0, 0), 5.0)
    grain = np.clip((lum - local) * 3.0, -0.5, 0.5)
    ink_a = np.clip(a * (1.0 + grain_k * grain), 0, 1)

    # 下右高光边 + 上左浅阴影（压印/印花）
    sh_hi = cv2.warpAffine(a, np.float32([[1, 0, 1.4], [0, 1, 2.4]]), (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
    hi = np.clip(sh_hi - a, 0, 1)
    sh_out = cv2.warpAffine(a, np.float32([[1, 0, -1.2], [0, 1, -1.8]]), (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
    outer_sh = np.clip(sh_out - a, 0, 1) * 0.35

    d = np.clip(ink_a + outer_sh, 0, 1)
    out = b * (1.0 - dark_k * d[..., None])
    if tint is not None:
        t = np.array(tint, np.float32) / 255.0
        out = out * (1.0 - tint_k * ink_a[..., None]) + t * tint_k * ink_a[..., None]
    out = out + hi_k * hi[..., None] * np.array(hi_col, np.float32) * 0.45
    return (np.clip(out, 0, 1) * 255).astype(np.uint8)

# ---------- 3. 五个桌面风格 ----------
TABLES = [
    (1, "黑皮金边", dict(dark_k=0.46, hi_k=1.15, tint=(196, 158, 98), tint_k=0.20, hi_col=(1.0, 0.90, 0.72), grain_k=0.18)),
    (2, "沙滩",     dict(dark_k=0.26, hi_k=0.62, tint=(84, 38, 16),  tint_k=0.16, hi_col=(1.0, 0.90, 0.76), grain_k=0.26)),
    (3, "冰雪",     dict(dark_k=0.32, hi_k=0.95, tint=(38, 70, 98),  tint_k=0.15, hi_col=(0.90, 0.97, 1.0), grain_k=0.22)),
    (4, "绿绒",     dict(dark_k=0.44, hi_k=0.72, tint=(2, 24, 12),   tint_k=0.14, hi_col=(0.86, 1.0, 0.88), grain_k=0.20)),
    (5, "深蓝",     dict(dark_k=0.44, hi_k=0.78, tint=(10, 30, 70),   tint_k=0.16, hi_col=(0.80, 0.90, 1.0), grain_k=0.12)),
]

def write_meta(png_path, w, h):
    raw_uuid = str(uuid.uuid4()); sub_uuid = str(uuid.uuid4())
    name = os.path.splitext(os.path.basename(png_path))[0]
    meta = {
        "ver": "2.3.7", "uuid": raw_uuid, "importer": "texture", "type": "sprite",
        "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
        "genMipmaps": False, "packable": False, "width": w, "height": h, "platformSettings": {},
        "subMetas": {name: {
            "ver": "1.0.6", "uuid": sub_uuid, "importer": "sprite-frame",
            "rawTextureUuid": raw_uuid, "trimType": "none", "trimThreshold": 1,
            "rotated": False, "offsetX": 0, "offsetY": 0, "trimX": 0, "trimY": 0,
            "width": w, "height": h, "rawWidth": w, "rawHeight": h,
            "borderTop": 0, "borderBottom": 0, "borderLeft": 0, "borderRight": 0, "subMetas": {}
        }}
    }
    json.dump(meta, open(png_path + ".meta", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return sub_uuid

def make_overlay_rgba(mask, style, tw=500, th=162):
    """把压印/印花效果烘焙成透明底 RGBA 贴图（游戏里用普通 alpha 叠加即可复现）"""
    m = cv2.resize(mask, (tw, th), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    m = cv2.GaussianBlur(m, (0, 0), 0.8)
    def shift(a, dx, dy):
        return cv2.warpAffine(a, np.float32([[1, 0, dx], [0, 1, dy]]), (tw, th), flags=cv2.INTER_LINEAR, borderValue=0)
    hi = np.clip(shift(m, 2.8, 4.8) - m, 0, 1)
    outer = np.clip(shift(m, -2.4, -3.6) - m, 0, 1) * 0.35
    dark_k = style["dark_k"]; hi_k = style["hi_k"]
    tint = np.array(style["tint"], np.float32) / 255.0; tint_k = style["tint_k"]
    hi_col = np.array(style["hi_col"], np.float32)
    c1 = np.clip(tint * (tint_k / max(dark_k, 1e-4)), 0, 1)
    a_dark = np.clip(dark_k * m + outer, 0, 1)
    c2 = hi_col
    a_hi = np.clip(hi_k * hi * 0.45 * 1.15, 0, 1)
    alpha = a_dark + a_hi * (1 - a_dark)
    premul = c1[None, None, :] * a_dark[..., None] + c2[None, None, :] * (a_hi * (1 - a_dark))[..., None]
    rgb = np.where(alpha[..., None] > 1e-5, premul / np.maximum(alpha[..., None], 1e-5), 0)
    rgba = np.dstack([np.clip(rgb * 255, 0, 255), np.clip(alpha * 255, 0, 255)]).astype(np.uint8)
    return rgba

def main():
    mask = build_logo_mask()
    # 单独导出干净透明底 LOGO 设计稿（半透明香槟金，方便查看造型）
    logo_rgba = np.zeros((mask.shape[0], mask.shape[1], 4), np.uint8)
    logo_rgba[:, :, 0] = 226; logo_rgba[:, :, 1] = 196; logo_rgba[:, :, 2] = 142
    logo_rgba[:, :, 3] = mask
    Image.fromarray(logo_rgba, "RGBA").save(os.path.join(OUT, "NGPOKER-桌面LOGO-透明底.png"))

    previews = []
    for idx, name, style in TABLES:
        rgba = make_overlay_rgba(mask, style, 500, 162)
        tex_path = os.path.join(TEX_OUT, f"table_logo_{idx}.png")
        Image.fromarray(rgba, "RGBA").save(tex_path, optimize=True)
        sub_uuid = write_meta(tex_path, 500, 162)
        print("texture", os.path.relpath(tex_path, ROOT), sub_uuid)

        src = Image.open(os.path.join(ROOT, f"assets/resources/zuotype/{idx}.jpg")).convert("RGB").resize((750, 1624), Image.LANCZOS)
        bg = np.array(src).astype(np.float32) / 255.0
        fg = np.array(Image.fromarray(rgba, "RGBA").resize((250, 81), Image.LANCZOS)).astype(np.float32) / 255.0
        x0, y0 = 250, 959
        a = fg[:, :, 3:4]
        out = bg.copy()
        out[y0:y0 + 81, x0:x0 + 250] = bg[y0:y0 + 81, x0:x0 + 250] * (1 - a) + fg[:, :, :3] * a
        im = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), "RGB")
        im.save(os.path.join(OUT, f"0{idx}-{name}-棋盘LOGO预览-1624.png"))
        previews.append((idx, name, im))
        crop = im.crop((210, 915, 540, 1085)).resize((660, 340), Image.LANCZOS)
        crop.save(os.path.join(OUT, f"0{idx}-{name}-局部放大.png"))

    # 透明贴图本身展示（棋盘格底）
    tex_sheet = Image.new("RGB", (5 * 310, 240), (18, 17, 17))
    for k, (idx, name, style) in enumerate(TABLES):
        t = Image.open(os.path.join(TEX_OUT, f"table_logo_{idx}.png")).convert("RGBA").resize((300, 97), Image.LANCZOS)
        chk = Image.new("RGB", (300, 120), (55, 55, 55))
        dc = ImageDraw.Draw(chk)
        for yy in range(0, 120, 12):
            for xx in range(0, 300, 12):
                if ((xx // 12) + (yy // 12)) % 2 == 0:
                    dc.rectangle([xx, yy, xx + 11, yy + 11], fill=(82, 82, 82))
        chk.paste(t, (0, 12), t)
        tex_sheet.paste(chk, (20 + k * 310, 80))
        d2 = ImageDraw.Draw(tex_sheet)
        d2.text((20 + k * 310 + 150, 42), f"{idx} {name} · 透明贴图", font=ImageFont.truetype("/System/Library/Fonts/STHeiti Medium.ttc", 20), fill=(225, 203, 166), anchor="mm")
    tex_sheet.save(os.path.join(OUT, "NGPOKER-独立透明贴图-五套.png"))

    # 总览：5 列桌面全图 + 下方局部
    W_sheet = 5 * 310 + 40
    H_sheet = 1000
    sheet = Image.new("RGB", (W_sheet, H_sheet), (14, 13, 13))
    d = ImageDraw.Draw(sheet)
    f_title = ImageFont.truetype("/System/Library/Fonts/STHeiti Medium.ttc", 34)
    f_sub = ImageFont.truetype("/System/Library/Fonts/STHeiti Light.ttc", 19)
    f_name = ImageFont.truetype("/System/Library/Fonts/STHeiti Medium.ttc", 22)
    d.text((W_sheet // 2, 44), "NG POKER 桌面 LOGO · 独立透明贴图叠加预览", font=f_title, fill=(232, 208, 168), anchor="mm")
    d.text((W_sheet // 2, 82), "独立 500×162 透明贴图叠加在桌面上（节点 250×81，中心 375,1000）；位置/缩放/透明度可在编辑器中直接调整", font=f_sub, fill=(168, 158, 148), anchor="mm")
    for k, (idx, name, im) in enumerate(previews):
        x = 20 + k * 310
        thumb = im.resize((300, 650), Image.LANCZOS)
        sheet.paste(thumb, (x, 112))
        d.rectangle([x, 112, x + 299, 112 + 649], outline=(70, 54, 38), width=1)
        d.text((x + 150, 790), f"{idx}  {name}", font=f_name, fill=(231, 207, 166), anchor="mm")
        crop = im.crop((210, 915, 540, 1085)).resize((300, 155), Image.LANCZOS)
        sheet.paste(crop, (x, 818))
        d.rectangle([x, 818, x + 299, 818 + 154], outline=(70, 54, 38), width=1)
    sheet.save(os.path.join(OUT, "00-五桌面LOGO效果总览.png"))

if __name__ == "__main__":
    main()
