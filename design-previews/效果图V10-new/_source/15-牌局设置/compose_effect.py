# -*- coding: utf-8 -*-
"""牌局设置 V10 效果图合成：黑红玻璃金弹窗 + NG Poker 三套牌背 + 红色默认桌面。"""
import os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

ROOT = "/Volumes/SSD/qing"
HERE = os.path.dirname(os.path.abspath(__file__))
PREV = os.path.join(ROOT, "design-previews/效果图V10-new/15-牌局设置")
W, H = 750, 1624
FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"


def rgb_to_hsv_np(arr):
    arr = arr.astype(np.float64) / 255.0
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    mx = arr.max(axis=-1); mn = arr.min(axis=-1); df = mx - mn
    h = np.zeros_like(mx)
    mask = df > 1e-9
    rm = mask & (mx == r); gm = mask & (mx == g); bm = mask & (mx == b)
    h[rm] = ((g[rm] - b[rm]) / df[rm]) % 6
    h[gm] = (b[gm] - r[gm]) / df[gm] + 2
    h[bm] = (r[bm] - g[bm]) / df[bm] + 4
    h = h / 6.0
    s = np.where(mx > 1e-9, df / mx, 0)
    return h, s, mx


def hsv_to_rgb_np(h, s, v):
    h = (h % 1.0) * 6
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    p = v * (1 - s); q = v * (1 - f * s); t = v * (1 - (1 - f) * s)
    out = np.zeros(h.shape + (3,))
    for k, (rr, gg, bb) in enumerate([(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)]):
        m = i == k
        out[m, 0] = rr[m]; out[m, 1] = gg[m]; out[m, 2] = bb[m]
    return np.clip(out * 255, 0, 255).astype(np.uint8)


def make_red_table(w=W, h=H):
    """参考现有桌面 1-3 的抽象渐变语言：四周压暗，中心暗红聚光，细颗粒。"""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    u = (xx - w / 2) / (w * 0.62)
    v = (yy - h * 0.47) / (h * 0.52)
    d2 = u * u + v * v
    core = np.exp(-d2 * 1.25)
    mid = np.exp(-d2 * 0.42)
    base = np.zeros((h, w, 3))
    # 边缘近黑酒红；中心深红聚光
    base[..., 0] = 15 + 20 * mid + 80 * core
    base[..., 1] = 5 + 4 * mid + 10 * core
    base[..., 2] = 8 + 5 * mid + 17 * core
    # 顶部与底部微弱暖红光晕（与 V10 弹窗呼应）
    topg = np.exp(-(((xx - w / 2) / (w * 0.42)) ** 2 + ((yy - 30) / (h * 0.17)) ** 2))
    botg = np.exp(-(((xx - w / 2) / (w * 0.46)) ** 2 + ((yy - h + 20) / (h * 0.17)) ** 2))
    base[..., 0] += topg * 30 + botg * 24
    base[..., 1] += topg * 5 + botg * 4
    base[..., 2] += topg * 8 + botg * 6
    rng = np.random.default_rng(1216)
    noise = rng.normal(0, 1.5, (h, w, 1))
    base += noise
    im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    # 极轻的布纹颗粒（只叠加 2% 透明度）
    grain = rng.normal(0, 1, (h, w)).astype(np.float32)
    grain = (grain - grain.min()) / (grain.max() - grain.min())
    gim = Image.fromarray((grain * 255).astype(np.uint8), "L")
    ov = Image.new("RGBA", (w, h), (255, 190, 170, 0))
    ov.putalpha(gim.point(lambda p: int(p * 0.035)))
    im.alpha_composite(ov)
    return im


def rr_mask(size, radius, ss=4):
    w, h = size
    m = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius=radius * ss, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def rounded_img(im, radius):
    im = im.convert("RGBA")
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.paste(im, (0, 0), rr_mask(im.size, radius))
    return out


def gold_text_layer(w, h, text, size, spacing=2, top=(255, 244, 214), bot=(236, 182, 104),
                    shadow=True, stroke_col=(86, 38, 16, 210), stroke_w=1):
    """4x 超采样暖金渐变文字层。"""
    S = 4
    W4, H4 = w * S, h * S
    font = ImageFont.truetype(FONT, size * S, index=1)
    sp = spacing * S
    widths = [font.getbbox(ch)[2] - font.getbbox(ch)[0] for ch in text]
    total = sum(widths) + sp * (len(text) - 1)
    x0 = (W4 - total) // 2

    grad = Image.new("RGBA", (W4, H4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    cx = x0
    for ch, cw in zip(text, widths):
        gd.text((cx, H4 // 2), ch, font=font, fill=(255, 255, 255, 255), anchor="lm")
        cx += cw + sp
    arr = np.array(grad)
    alpha = arr[..., 3].copy()
    ys = np.linspace(0, 1, H4).reshape(H4, 1)
    color = (np.array(top)[None, None, :] * (1 - ys[..., None]) + np.array(bot)[None, None, :] * ys[..., None]).astype(np.uint8)
    arr[..., :3] = color
    arr[..., 3] = alpha
    grad = Image.fromarray(arr, "RGBA")

    out = Image.new("RGBA", (W4, H4), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", (W4, H4), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        cx = x0
        for ch, cw in zip(text, widths):
            sd.text((cx + 1 * S, H4 // 2 + 2 * S), ch, font=font, fill=(0, 0, 0, 170), anchor="lm",
                    stroke_width=2 * S, stroke_fill=(0, 0, 0, 140))
            cx += cw + sp
        sh = sh.filter(ImageFilter.GaussianBlur(2.0 * S))
        out.alpha_composite(sh)
    if stroke_w > 0:
        st = Image.new("RGBA", (W4, H4), (0, 0, 0, 0))
        std = ImageDraw.Draw(st)
        cx = x0
        for ch, cw in zip(text, widths):
            std.text((cx, H4 // 2), ch, font=font, fill=None, anchor="lm",
                     stroke_width=stroke_w * S, stroke_fill=stroke_col)
            cx += cw + sp
        out.alpha_composite(st)
    out.alpha_composite(grad)
    return out.resize((w, h), Image.LANCZOS)


def recolor_blue_to_red(im):
    """把 V8 蓝色桌面缩略图转成同结构的绯红桌面缩略图，保留金边。"""
    rgba = np.array(im.convert("RGBA"))
    rgb = rgba[..., :3].copy()
    h, s, v = rgb_to_hsv_np(rgb)
    # 仅替换蓝色系像素（h 0.48~0.75），金边/琥珀不受影响
    m = (h > 0.48) & (h < 0.78) & (s > 0.25)
    h2 = h.copy()
    h2[m] = 0.972 + (h[m] - 0.48) * 0.06   # 340~356 度深红
    s2 = s.copy()
    s2[m] = np.clip(s[m] * 1.10 + 0.03, 0, 1)
    v2 = v.copy()
    v2[m] = np.clip(v[m] * 1.07, 0, 1)
    rgb_new = hsv_to_rgb_np(h2, s2, v2)
    rgba[..., :3] = rgb_new
    return Image.fromarray(rgba, "RGBA")


def grade_card(im, fn):
    """满版珠宝色牌背：略收饱和度与锐度，保持层次丰富、明朗高级、不刺眼。"""
    arr = np.array(im.convert("RGB")).astype(np.float64)
    h, s, v = rgb_to_hsv_np(arr)
    arr = hsv_to_rgb_np(h, np.clip(s * 0.93, 0, 1), v).astype(np.float64)
    arr = 128 + (arr - 128) * 1.03
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def crop_back(raw, box, size=(138, 190), radius=9):
    im = Image.open(raw).convert("RGB")
    if box is not None:
        im = im.crop(box)
        im = grade_card(im, os.path.basename(raw))
    else:
        # 程序化矢量牌背已自带圆角透明，直接缩放
        src = Image.open(raw).convert("RGBA").resize(size, Image.LANCZOS)
        return src
    im = im.resize(size, Image.LANCZOS)
    return rounded_img(im, radius)


def check_badge(size=30):
    """金色圆形对勾徽章。"""
    S = 4
    s = size * S
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # glow shadow
    sh = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((2 * S, 2 * S, s - 2 * S, s - 2 * S), fill=(0, 0, 0, 190))
    sh = sh.filter(ImageFilter.GaussianBlur(2.2 * S))
    im.alpha_composite(sh)
    # outer gold ring
    d.ellipse((0, 0, s - 1, s - 1), fill=(78, 40, 14, 255))
    d.ellipse((0.8 * S, 0.8 * S, s - 1 - 0.8 * S, s - 1 - 0.8 * S), fill=(226, 184, 112, 255))
    d.ellipse((2.4 * S, 2.4 * S, s - 1 - 2.4 * S, s - 1 - 2.4 * S), fill=(255, 232, 184, 255))
    # inner dark disc
    d.ellipse((4.2 * S, 4.2 * S, s - 1 - 4.2 * S, s - 1 - 4.2 * S), fill=(38, 20, 14, 255))
    # check
    pts = [(s * 0.29, s * 0.52), (s * 0.44, s * 0.66), (s * 0.72, s * 0.35)]
    d.line(pts, fill=(84, 42, 16, 255), width=int(4.2 * S), joint="curve")
    d.line(pts, fill=(255, 226, 168, 255), width=int(2.8 * S), joint="curve")
    return im.resize((size, size), Image.LANCZOS)


def close_button(size=58):
    S = 4
    s = size * S
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    sh = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((3 * S, 4 * S, s - 3 * S, s - 2 * S), fill=(0, 0, 0, 190))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3 * S)))
    d = ImageDraw.Draw(im)
    d.ellipse((3.5 * S, 3.5 * S, s - 3.5 * S, s - 3.5 * S), fill=(34, 15, 14, 245))
    d.ellipse((3.5 * S, 3.5 * S, s - 3.5 * S, s - 3.5 * S), outline=(198, 154, 86, 255), width=int(2.4 * S))
    d.ellipse((6.8 * S, 6.8 * S, s - 6.8 * S, s - 6.8 * S), outline=(120, 78, 40, 255), width=int(1.0 * S))
    cx = s / 2
    r = s * 0.18
    for col, wd, off in [((74, 38, 18, 255), 5.6, 1.0), ((248, 228, 196, 255), 3.2, 0)]:
        d.line((cx - r, cx - r + off * S, cx + r, cx + r + off * S), fill=col, width=int(wd * S))
        d.line((cx - r, cx + r + off * S, cx + r, cx - r + off * S), fill=col, width=int(wd * S))
    return im.resize((size, size), Image.LANCZOS)


def control_box(w, h, radius=18):
    S = 4
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * S - 1, h * S - 1), radius=radius * S, fill=(16, 9, 12, 205))
    # subtle vertical gradient fill
    grad = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    gd.rounded_rectangle((1 * S, 1 * S, w * S - 1 - S, h * S - 1 - S), radius=(radius - 1) * S, fill=(34, 16, 20, 120))
    im.alpha_composite(grad)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((1 * S, 1 * S, w * S - 1 - S, h * S - 1 - S), radius=(radius - 1) * S,
                        outline=(188, 146, 86, 190), width=int(1.4 * S))
    d.rounded_rectangle((4 * S, 4 * S, w * S - 4 * S, h * S - 4 * S), radius=(radius - 4) * S,
                        outline=(102, 66, 40, 110), width=int(0.9 * S))
    return im.resize((w, h), Image.LANCZOS)


def draw_header(canvas, x, cy, icon_path, icon_h, text, right_x):
    icon = Image.open(icon_path).convert("RGBA")
    scale = icon_h / icon.height
    icon = icon.resize((int(icon.width * scale), icon_h), Image.LANCZOS)
    canvas.alpha_composite(icon, (int(x), int(cy - icon_h / 2)))
    tx = int(x + icon.width + 12)
    th = 40
    tw = 200
    tl = gold_text_layer(tw, th, text, 27, spacing=2, top=(255, 243, 212), bot=(226, 166, 92), shadow=True, stroke_w=0)
    # left aligned: rebuild left aligned by cropping actual bbox
    bbox = tl.getbbox()
    tl = tl.crop(bbox)
    canvas.alpha_composite(tl, (tx, int(cy - tl.height / 2)))
    line_x0 = tx + tl.width + 18
    line_y = int(cy)
    d = ImageDraw.Draw(canvas)
    # gradient gold line fading to right
    for i in range(int(right_x - line_x0)):
        t = i / max(1, (right_x - line_x0))
        a = int(150 * (1 - t) + 30 * t)
        col = (212, 170, 104, a)
        d.line((line_x0 + i, line_y, line_x0 + i + 1, line_y), fill=col, width=1)
    # diamond endpoint
    r = 4
    d.polygon([(right_x, line_y - r), (right_x + r, line_y), (right_x, line_y + r), (right_x - r, line_y)],
              fill=(238, 196, 124, 220))


def main():
    os.makedirs(PREV, exist_ok=True)
    table_bg = make_red_table()
    table_bg.convert("RGB").save(os.path.join(PREV, "03-红色桌面.png"))

    canvas = table_bg.copy()
    # 弹窗后方的柔和暗角/光晕，避免纯平背景
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.ellipse((375 - 390, 811 - 600, 375 + 390, 811 + 600), fill=(0, 0, 0, 58))
    shade = shade.filter(ImageFilter.GaussianBlur(80))
    canvas.alpha_composite(shade)

    # ---- 弹窗底板 ----
    P = 294
    px, py = 30, P
    raw = Image.open(os.path.join(HERE, "panel.png")).convert("RGB")
    panel = raw.crop((56, 147, 1194, 1736)).resize((690, 1035), Image.LANCZOS)
    # 略压冷调、偏暖金，使边框与 V10 黑红玻璃金体系一致
    pa = np.array(panel).astype(np.float64)
    pa[..., 0] = np.clip(pa[..., 0] * 1.02, 0, 255)
    pa[..., 1] = np.clip(pa[..., 1] * 0.93, 0, 255)
    pa[..., 2] = np.clip(pa[..., 2] * 0.80, 0, 255)
    panel = Image.fromarray(pa.astype(np.uint8), "RGB")
    panel = rounded_img(panel, 110)
    # 面板投影
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((px + 4, py + 14, px + 690 - 4, py + 1035 + 18), radius=110, fill=(0, 0, 0, 170))
    canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)))
    canvas.alpha_composite(panel, (px, py))

    # ---- 标题铭牌（黑底 screen 融合）----
    plate_raw = Image.open(os.path.join(HERE, "title_plate.png")).convert("RGB")
    # 裁掉上下纯黑留白
    pa = np.array(plate_raw).astype(int)
    b = pa.max(axis=2)
    ys, xs = np.where(b > 26)
    plate = plate_raw.crop((max(0, xs.min() - 4), max(0, ys.min() - 4), min(plate_raw.width, xs.max() + 5), min(plate_raw.height, ys.max() + 5)))
    pw, ph = 420, int(round(420 * plate.height / plate.width))
    plate = plate.resize((pw, ph), Image.LANCZOS)
    # 以亮度做平滑抠底：只保留铭牌金边、装饰与暗红微光，彻底去掉黑底矩形
    lum = np.array(plate).max(axis=2).astype(np.float32)
    amask = np.clip((lum - 14) / 42.0, 0, 1)
    amask = amask * amask * (3 - 2 * amask)
    plate_rgba = plate.convert("RGBA")
    plate_rgba.putalpha(Image.fromarray((amask * 255).astype(np.uint8), "L"))
    tx, ty = (690 - pw) // 2, 32
    canvas.alpha_composite(plate_rgba, (px + tx, py + ty))
    # 标题文字
    title = gold_text_layer(320, 54, "牌局设置", 33, spacing=5, top=(255, 246, 220), bot=(230, 176, 104), shadow=True, stroke_w=1)
    canvas.alpha_composite(title, (px + (690 - title.width) // 2, py + ty + (ph - title.height) // 2 - 1))

    # ---- 关闭按钮 ----
    cb = close_button(56)
    canvas.alpha_composite(cb, (px + 690 - 38 - cb.width, py + 40))

    # ---- 内容区坐标 ----
    L, R = 88, 602  # 面板内玻璃安全区（相对 px）
    # 1. 选择桌面
    draw_header(canvas, px + L, py + 145, os.path.join(ROOT, "assets/V7/settings_v8_table_icon.png"), 40, "选择桌面", px + R)
    thumb_w, thumb_h = 94, 156
    gap = (R - L - 5 * thumb_w) / 4
    ty0 = py + 172
    # 新 5 个桌面：红(默认) + 蓝/绿/青/紫（去掉旧金色第 5 个）
    table_srcs = ["red", "1", "2", "3", "4"]
    red_thumb = recolor_blue_to_red(Image.open(os.path.join(ROOT, "assets/V7/settings_v8_table_1.png")))
    sel_frame = Image.open(os.path.join(ROOT, "assets/V7/settings_v8_table_1_selected.png")).convert("RGBA").resize((thumb_w, thumb_h), Image.LANCZOS)
    for i, src in enumerate(table_srcs):
        im = red_thumb if src == "red" else Image.open(os.path.join(ROOT, f"assets/V7/settings_v8_table_{src}.png")).convert("RGBA")
        im = im.resize((thumb_w, thumb_h), Image.LANCZOS)
        x = int(round(px + L + i * (thumb_w + gap)))
        if i == 0:
            # glow around selected
            glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(glow).rounded_rectangle((x - 2, ty0 - 2, x + thumb_w + 2, ty0 + thumb_h + 2), radius=14, outline=(255, 196, 110, 160), width=5)
            canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7)))
            canvas.alpha_composite(im, (x, ty0))
            canvas.alpha_composite(sel_frame, (x, ty0))
        else:
            canvas.alpha_composite(im, (x, ty0))

    # 2. 选择牌背
    h2y = py + 368
    draw_header(canvas, px + L, h2y, os.path.join(ROOT, "assets/V7/settings_v8_back_icon.png"), 38, "选择牌背", px + R)
    cw, ch = 132, 182
    cgap = 24
    cx0 = px + (690 - (3 * cw + 2 * cgap)) // 2
    cy0 = py + 394
    backs = [
        ("vector_sapphire.png", None),
        ("vector_ruby.png", None),
        ("vector_emerald.png", None),
    ]
    badge = check_badge(30)
    for i, (fn, box) in enumerate(backs):
        card = crop_back(os.path.join(HERE, fn), box, (cw, ch), 9)
        x = cx0 + i * (cw + cgap)
        # 卡牌柔和投影
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((x + 1, cy0 + 4, x + cw - 1, cy0 + ch + 7), radius=10, fill=(0, 0, 0, 170))
        canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
        if i == 0:
            # 选中金边外发光
            glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            gd.rounded_rectangle((x - 4, cy0 - 4, x + cw + 4, cy0 + ch + 4), radius=13, outline=(255, 198, 112, 175), width=6)
            canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(8)))
            canvas.alpha_composite(card, (x, cy0))
            d = ImageDraw.Draw(canvas)
            d.rounded_rectangle((x - 2, cy0 - 2, x + cw + 1, cy0 + ch + 1), radius=11, outline=(248, 214, 152, 255), width=3)
            d.rounded_rectangle((x, cy0, x + cw - 1, cy0 + ch - 1), radius=9, outline=(116, 70, 32, 220), width=1)
            canvas.alpha_composite(badge, (x + cw - badge.width + 2, cy0 + ch - badge.height + 3))
        else:
            canvas.alpha_composite(card, (x, cy0))
            d = ImageDraw.Draw(canvas)
            d.rounded_rectangle((x, cy0, x + cw - 1, cy0 + ch - 1), radius=9, outline=(146, 106, 60, 130), width=1)

    # 3. 控制区
    box_x, box_y = px + L, py + 606
    box_w, box_h = R - L, 300
    canvas.alpha_composite(control_box(box_w, box_h, 18), (box_x, box_y))

    toggle = Image.open(os.path.join(ROOT, "assets/V10/11-游戏设置/settings/toggle_on.png")).convert("RGBA")
    tw_, th_ = 70, 35
    toggle = toggle.resize((tw_, th_), Image.LANCZOS)
    tog_x = box_x + box_w - 22 - tw_
    label_x = box_x + 76

    def put_icon(path, height, cy):
        ic = Image.open(path).convert("RGBA")
        ic = ic.resize((int(ic.width * height / ic.height), height), Image.LANCZOS)
        canvas.alpha_composite(ic, (box_x + 20, int(cy - height / 2)))
        return ic

    # 游戏音效
    r1 = box_y + 52
    ic = put_icon(os.path.join(ROOT, "assets/V7/settings_v8_sound_icon.png"), 42, r1)
    txt = gold_text_layer(220, 38, "游戏音效", 24, spacing=1, top=(246, 236, 218), bot=(214, 192, 160), shadow=True, stroke_w=0)
    txt = txt.crop(txt.getbbox())
    canvas.alpha_composite(txt, (box_x + 78, int(r1 - txt.height / 2)))
    canvas.alpha_composite(toggle, (tog_x, int(r1 - th_ / 2)))

    # 语音聊天
    r2 = box_y + 122
    put_icon(os.path.join(ROOT, "assets/V7/settings_v8_voice_icon.png"), 46, r2)
    txt = gold_text_layer(220, 38, "语音聊天", 24, spacing=1, top=(246, 236, 218), bot=(214, 192, 160), shadow=True, stroke_w=0)
    txt = txt.crop(txt.getbbox())
    canvas.alpha_composite(txt, (box_x + 78, int(r2 - txt.height / 2)))
    canvas.alpha_composite(toggle, (tog_x, int(r2 - th_ / 2)))

    # divider
    d = ImageDraw.Draw(canvas)
    dy = box_y + 168
    for i in range(box_w - 64):
        t = i / (box_w - 64)
        a = int(60 + 90 * t * (1 - t) * 4 * 0.5)
        d.line((box_x + 32 + i, dy, box_x + 33 + i, dy), fill=(196, 152, 90, min(130, a)), width=1)

    # 下注聚光灯
    r3 = box_y + 236
    put_icon(os.path.join(ROOT, "assets/V7/settings_v8_spotlight_icon.png"), 54, r3)
    t1 = gold_text_layer(220, 32, "下注聚光灯", 24, spacing=1, top=(246, 236, 218), bot=(214, 192, 160), shadow=True, stroke_w=0).crop((0, 0, 220, 32))
    t1 = t1.crop(t1.getbbox())
    canvas.alpha_composite(t1, (box_x + 78, int(r3 - 17 - t1.height / 2)))
    t2 = gold_text_layer(260, 25, "聚焦当前操作位置", 17, spacing=1, top=(196, 172, 138), bot=(160, 132, 100), shadow=False, stroke_w=0)
    t2 = t2.crop(t2.getbbox())
    canvas.alpha_composite(t2, (box_x + 79, int(r3 + 15 - t2.height / 2)))
    canvas.alpha_composite(toggle, (tog_x, int(r3 - th_ / 2)))

    out = os.path.join(PREV, "01-牌局设置.png")
    canvas.convert("RGB").save(out, quality=95)
    print("saved", out)

    # ---- 独立牌背三套预览 ----
    sw, sh_ = 300, 414
    gap = 60
    sheet_w = 3 * sw + 2 * gap + 2 * 80
    sheet_h = sh_ + 2 * 70 + 46
    sheet = Image.new("RGBA", (sheet_w, sheet_h), (16, 10, 12, 255))
    # subtle red radial glow
    yy, xx = np.mgrid[0:sheet_h, 0:sheet_w].astype(np.float64)
    gl = np.exp(-(((xx - sheet_w / 2) / (sheet_w * 0.55)) ** 2 + ((yy - sheet_h / 2) / (sheet_h * 0.7)) ** 2))
    arr = np.array(sheet).astype(np.float64)
    arr[..., 0] += gl * 46; arr[..., 1] += gl * 10; arr[..., 2] += gl * 14
    sheet = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    names = ["皇家蓝 · 鎏金", "宝石红 · 鎏金", "祖母绿 · 鎏金"]
    for i, ((fn, box), nm) in enumerate(zip(backs, names)):
        card = crop_back(os.path.join(HERE, fn), box, (sw, sh_), 22)
        x = 80 + i * (sw + gap)
        y = 70
        shd = Image.new("RGBA", (sheet_w, sheet_h), (0, 0, 0, 0))
        ImageDraw.Draw(shd).rounded_rectangle((x + 2, y + 8, x + sw - 2, y + sh_ + 14), radius=24, fill=(0, 0, 0, 190))
        sheet.alpha_composite(shd.filter(ImageFilter.GaussianBlur(12)))
        sheet.alpha_composite(card, (x, y))
        d = ImageDraw.Draw(sheet)
        d.rounded_rectangle((x, y, x + sw - 1, y + sh_ - 1), radius=22, outline=(168, 126, 76, 160), width=2)
        lab = gold_text_layer(360, 38, nm, 24, spacing=2, top=(250, 236, 208), bot=(216, 168, 100), shadow=False, stroke_w=0)
        lb = lab.getbbox(); lab = lab.crop(lb)
        sheet.alpha_composite(lab, (x + (sw - lab.width) // 2, y + sh_ + 22))
    sheet.convert("RGB").save(os.path.join(PREV, "02-牌背三套.png"), quality=95)
    print("saved 02, 03")


if __name__ == "__main__":
    main()