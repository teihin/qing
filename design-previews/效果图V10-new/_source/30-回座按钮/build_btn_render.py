from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np, os

ROOT = "/Volumes/SSD/qing"
OUT = f"{ROOT}/design-previews/效果图V10-new/30-回座按钮"
SRC = "/Users/yy/Library/Application Support/Doubao/ClipboardTemp/ccdd4c7b-3005-4c93-9b7f-7c463e361749.png"
FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"

def font(size, bold=True, ss=1):
    return ImageFont.truetype(FONT, int(round(size * ss)), index=1 if bold else 0)

def vgrad_arr(w, h, stops):
    arr = np.zeros((h, w, 4), dtype=np.float32)
    ys = np.linspace(0, 1, h)
    ts = [x[0] for x in stops]; vals = [x[1] for x in stops]
    out = np.zeros((h, 3), dtype=np.float32)
    for i, y in enumerate(ys):
        for j in range(len(ts) - 1):
            if ts[j] <= y <= ts[j + 1]:
                u = (y - ts[j]) / max(1e-6, ts[j + 1] - ts[j])
                out[i] = [vals[j][k] * (1 - u) + vals[j + 1][k] * u for k in range(3)]
                break
        else:
            out[i] = vals[-1]
    arr[:, :, :3] = out[:, None, :]
    arr[:, :, 3] = 255
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

def rmask(w, h, r):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    return m

def render_button(logical_w=194, logical_h=64, ss=4):
    """Return RGBA high-res (logical_w*ss x logical_h*ss) with subtle ambient shadow omitted."""
    W, H = int(logical_w * ss), int(logical_h * ss)
    def v(x): return int(round(x * ss))
    r = 31.5
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    # ---- outer rim (metallic champagne gold) ----
    rim = vgrad_arr(W, H, [
        (0.0, (255, 244, 208)),
        (0.14, (247, 214, 158)),
        (0.38, (214, 161, 96)),
        (0.60, (156, 104, 58)),
        (0.80, (226, 181, 116)),
        (1.0, (126, 80, 42)),
    ])
    rim.putalpha(rmask(W, H, v(r)))
    img.alpha_composite(rim)

    # dark outer contour for separation against table
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([v(0.6), v(0.6), W - v(0.6) - 1, H - v(0.6) - 1], radius=v(r), outline=(78, 42, 26, 210), width=v(0.9))

    # ---- inner glass body ----
    inset = 3.6
    bw, bh = v(logical_w - inset * 2), v(logical_h - inset * 2)
    body = vgrad_arr(bw, bh, [
        (0.0, (74, 20, 30)),
        (0.32, (48, 12, 18)),
        (0.72, (31, 8, 12)),
        (1.0, (20, 5, 8)),
    ])
    body.putalpha(rmask(bw, bh, v(r - inset)))
    # inner crimson ambient glow
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
    cx, cy = bw * 0.50, bh * 0.50
    dist = np.sqrt(((xx - cx) / (bw * 0.40)) ** 2 + ((yy - cy) / (bh * 0.62)) ** 2)
    glow_a = np.clip(1 - dist, 0, 1) ** 1.8 * 155
    glow = np.zeros((bh, bw, 4), dtype=np.uint8)
    glow[:, :, 0] = 168; glow[:, :, 1] = 28; glow[:, :, 2] = 44
    glow[:, :, 3] = glow_a.astype(np.uint8)
    glow_im = Image.fromarray(glow, "RGBA")
    glow_im.putalpha(Image.composite(glow_im.getchannel("A"), Image.new("L", (bw, bh), 0), rmask(bw, bh, v(r - inset))))
    body.alpha_composite(glow_im)

    # top glass gloss
    yy2 = yy / max(1, bh - 1)
    ga = (np.clip(1 - yy2 / 0.46, 0, 1) ** 1.5 * 54).astype(np.uint8)
    gl = np.zeros((bh, bw, 4), dtype=np.uint8)
    gl[:, :, 0] = 255; gl[:, :, 1] = 228; gl[:, :, 2] = 190
    gl[:, :, 3] = ga
    gl_im = Image.fromarray(gl, "RGBA")
    gl_im.putalpha(Image.composite(gl_im.getchannel("A"), Image.new("L", (bw, bh), 0), rmask(bw, bh, v(r - inset))))
    body.alpha_composite(gl_im)

    # diagonal crystal glass streak reflection (clipped to body)
    streak = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    sd = ImageDraw.Draw(streak)
    sd.polygon([(v(-10), v(-10)), (v(logical_w * 0.34), v(-10)), (v(logical_w * 0.20), v(logical_h)), (v(-10), v(logical_h))], fill=(255, 238, 214, 18))
    sd.polygon([(v(logical_w * 0.42), v(-10)), (v(logical_w * 0.48), v(-10)), (v(logical_w * 0.34), v(logical_h)), (v(logical_w * 0.28), v(logical_h))], fill=(255, 238, 214, 12))
    streak = streak.filter(ImageFilter.GaussianBlur(v(1.8)))
    streak.putalpha(Image.composite(streak.getchannel("A"), Image.new("L", (bw, bh), 0), rmask(bw, bh, v(r - inset))))
    body.alpha_composite(streak)

    # subtle bottom inner warm reflection line
    bd = ImageDraw.Draw(body)
    bd.line([(v(18), bh - v(4.2)), (bw - v(18), bh - v(4.2))], fill=(196, 48, 62, 88), width=v(1.0))

    # inner thin gold hairline
    bd.rounded_rectangle([v(1.2), v(1.2), bw - v(1.2) - 1, bh - v(1.2) - 1], radius=v(r - inset - 1.2), outline=(214, 164, 106, 195), width=v(0.9))

    img.alpha_composite(body, (v(inset), v(inset)))

    # ---- inner top rim highlight along upper edge ----
    hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl)
    hd.rounded_rectangle([v(4.5), v(4.0), W - v(4.5), H - v(4.0)], radius=v(r - 4.0), outline=(255, 236, 198, 60), width=v(0.8))
    img.alpha_composite(hl)

    # ---- ornaments: small diamonds + short lines flanking text ----
    d = ImageDraw.Draw(img)
    cy = logical_h / 2.0
    orn_col = (244, 208, 148, 228)
    def diamond(x, y, rad):
        d.polygon([(v(x), v(y - rad)), (v(x + rad), v(y)), (v(x), v(y + rad)), (v(x - rad), v(y))], fill=orn_col)
    # centering with text width approx 68lx; use 92 center
    cx_l = logical_w / 2.0
    text_w = 70.0
    left_x = cx_l - text_w / 2 - 13
    right_x = cx_l + text_w / 2 + 13
    diamond(left_x, cy, 2.7)
    diamond(right_x, cy, 2.7)
    # faint short lines outward
    d.line([(v(left_x - 13), v(cy)), (v(left_x - 4.5), v(cy))], fill=(196, 148, 98, 195), width=v(1.0))
    d.line([(v(right_x + 4.5), v(cy)), (v(right_x + 13), v(cy))], fill=(196, 148, 98, 195), width=v(1.0))

    # ---- text 回座 with gold vertical gradient + dark outline ----
    ft = font(33, True, ss)
    text = "回座"
    # temporary mask for text
    tm = Image.new("L", (W, H), 0)
    td = ImageDraw.Draw(tm)
    # manually spaced slightly: draw chars positions?
    bbox = td.textbbox((0, 0), text, font=ft)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = W / 2 - (bbox[0] + tw / 2)
    ty = H / 2 - (bbox[1] + th / 2)
    td.text((tx, ty), text, font=ft, fill=255)
    # outline layer
    outline = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(outline)
    od.text((tx, ty + v(1.2)), text, font=ft, fill=(18, 4, 7, 238), stroke_width=v(1.0), stroke_fill=(18, 4, 7, 238))
    od.text((tx, ty), text, font=ft, fill=(18, 4, 7, 238), stroke_width=v(1.0), stroke_fill=(18, 4, 7, 238))
    img.alpha_composite(outline)
    # gradient fill text
    grad = vgrad_arr(W, H, [(0.0, (255, 248, 226)), (0.40, (252, 228, 181)), (0.74, (240, 196, 130)), (1.0, (218, 165, 98))])
    grad.putalpha(tm)
    img.alpha_composite(grad)

    # tiny rim glints (subtle)
    glint = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glint)
    gd.ellipse([v(30), v(4.5), v(84), v(8.5)], fill=(255, 248, 226, 75))
    glint = glint.filter(ImageFilter.GaussianBlur(v(1.2)))
    glint.putalpha(Image.composite(glint.getchannel("A"), Image.new("L", (W, H), 0), rmask(W, H, v(r))))
    img.alpha_composite(glint)

    return img

def add_shadow_paste(dst, btn, cx, cy, shadow_alpha=150, blur=9, offset_y=5):
    W, H = dst.size
    px = int(round(cx - btn.width / 2))
    py = int(round(cy - btn.height / 2))
    alpha = btn.getchannel("A")
    # soft dark drop shadow
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh_layer = Image.new("RGBA", btn.size, (0, 0, 0, 0))
    sh_layer.putalpha(alpha.point(lambda x: int(x * shadow_alpha / 255)))
    sh.alpha_composite(sh_layer, (px, py + offset_y))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    dst.alpha_composite(sh)
    # faint warm gold ambient glow
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow_layer = Image.new("RGBA", btn.size, (235, 170, 92, 0))
    glow_layer.putalpha(alpha.point(lambda x: int(x * 55 / 255)))
    glow.alpha_composite(glow_layer, (px, py))
    glow = glow.filter(ImageFilter.GaussianBlur(max(3, blur)))
    dst.alpha_composite(glow)
    dst.alpha_composite(btn, (px, py))

def make_scene_mockup():
    import cv2
    shot = Image.open(SRC).convert("RGBA")
    arr = np.array(shot.convert("RGB"))
    h, w = arr.shape[:2]
    # paint out old blue button + green hand-drawn circle
    yy, xx = np.mgrid[0:h, 0:w]
    roi = (xx > 220) & (xx < 600) & (yy > 1120) & (yy < 1380)
    R, G, B = arr[:, :, 0].astype(int), arr[:, :, 1].astype(int), arr[:, :, 2].astype(int)
    green = (G > 55) & (G > R * 0.85) & (G > B + 15) & roi
    blue_btn = (xx > 300) & (xx < 505) & (yy > 1222) & (yy < 1298)
    mask = (((green | blue_btn).astype(np.uint8)) * 255)
    mask = cv2.dilate(mask, np.ones((11, 11), np.uint8), iterations=1)
    cleaned = cv2.inpaint(arr, mask, 7, cv2.INPAINT_TELEA)
    # restore subtle fabric grain in inpainted area
    rng = np.random.default_rng(7)
    grain = rng.normal(0, 2.2, cleaned.shape[:2])
    grain = cv2.GaussianBlur(grain.astype(np.float32), (0, 0), 1.0)
    sel = mask > 0
    for c in range(3):
        ch = cleaned[:, :, c].astype(np.float32)
        ch[sel] += grain[sel]
        cleaned[:, :, c] = np.clip(ch, 0, 255).astype(np.uint8)
    base = Image.fromarray(cleaned, "RGB").convert("RGBA")
    # new button sized to logical 194x64 at screenshot scale 800/750
    scale = w / 750.0
    btn_hi = render_button(194, 64, ss=4)
    target_w = int(round(194 * scale))
    target_h = int(round(64 * scale))
    btn = btn_hi.resize((target_w, target_h), Image.LANCZOS)
    cx, cy = 402, 1259
    add_shadow_paste(base, btn, cx, cy, shadow_alpha=155, blur=7, offset_y=4)
    out_path = f"{OUT}/01-回座按钮-实机效果图.png"
    base.convert("RGB").save(out_path)
    return out_path

def make_showcase():
    W, H = 1100, 620
    # deep wine studio backdrop with soft radial lighting
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = (xx - W * 0.5) / (W * 0.65), (yy - H * 0.48) / (H * 0.75)
    d = np.sqrt(nx * nx + ny * ny)
    base = np.zeros((H, W, 3), dtype=np.float32)
    base[:, :, 0] = 70 * np.clip(1 - d * 0.75, 0.2, 1) + 10
    base[:, :, 1] = 14 * np.clip(1 - d * 0.75, 0.2, 1) + 3
    base[:, :, 2] = 21 * np.clip(1 - d * 0.75, 0.2, 1) + 5
    # warm central glow
    glow = np.clip(1 - np.sqrt(((xx - W*0.5)/(W*0.52))**2 + ((yy - H*0.42)/(H*0.55))**2), 0, 1) ** 2
    base[:, :, 0] += glow * 74
    base[:, :, 1] += glow * 14
    base[:, :, 2] += glow * 15
    # subtle vignette
    base *= np.clip(1.05 - d * 0.35, 0.35, 1.05)[..., None]
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    # faint horizontal floor line / glow to ground button
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.ellipse([W*0.18, H*0.64, W*0.82, H*0.84], fill=(0, 0, 0, 100))
    ov = ov.filter(ImageFilter.GaussianBlur(42))
    img.alpha_composite(ov)
    btn = render_button(194, 64, ss=6).resize((660, 218), Image.LANCZOS)
    add_shadow_paste(img, btn, W // 2, H // 2 - 8, shadow_alpha=170, blur=18, offset_y=12)
    out_path = f"{OUT}/02-回座按钮-细节放大.png"
    img.convert("RGB").save(out_path)
    return out_path

if __name__ == "__main__":
    print(make_scene_mockup())
    print(make_showcase())
