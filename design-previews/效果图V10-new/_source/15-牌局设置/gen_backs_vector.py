# -*- coding: utf-8 -*-
"""程序化绘制三套 NG POKER 牌背：清晰矢量感 Art Deco 菱形织纹 + 鎏金 NG POKER 徽标。"""
import os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = "/Volumes/SSD/qing"
HERE = os.path.dirname(os.path.abspath(__file__))
PREV = os.path.join(ROOT, "design-previews/效果图V10-new/15-牌局设置")

OUT_W, OUT_H = 600, 828
SS = 2
W, H = OUT_W * SS, OUT_H * SS

DIDOT = "/System/Library/Fonts/Supplemental/Didot.ttc"
FUTURA = "/System/Library/Fonts/Supplemental/Futura.ttc"
BASK = "/System/Library/Fonts/Supplemental/Baskerville.ttc"

PALETTES = {
    "sapphire": dict(name="皇家蓝 · 鎏金", center=(58, 112, 184), edge=(14, 38, 88), accent=(236, 214, 170)),
    "ruby":     dict(name="宝石红 · 鎏金", center=(188, 58, 76),  edge=(92, 18, 34),  accent=(242, 220, 178)),
    "emerald":  dict(name="祖母绿 · 鎏金", center=(40, 142, 110), edge=(8, 58, 46),  accent=(238, 224, 184)),
}


def gold_gradient_mask(mask, w, h, top=(255, 248, 224), mid=(238, 204, 142), bot=(172, 116, 56)):
    """把 L 蒙版着色为金属暖金渐变（带柔和斜向高光）。"""
    m = np.array(mask).astype(np.float64) / 255.0
    ys = np.linspace(0, 1, h).reshape(h, 1)
    xs = np.linspace(0, 1, w).reshape(1, w)
    t = np.clip(ys * 0.9 + xs * 0.10, 0, 1)
    c0, c1, c2 = [np.array(c, dtype=np.float64) for c in (top, mid, bot)]
    t1 = np.clip(t * 2, 0, 1)[..., None]
    t2 = np.clip((t - 0.5) * 2, 0, 1)[..., None]
    col = np.where((t < 0.5)[..., None], c0 * (1 - t1) + c1 * t1, c1 * (1 - t2) + c2 * t2)
    # 斜向金属高光带
    band = np.exp(-(((xs * 0.75 + ys * 0.55) - 0.52) / 0.10) ** 2)
    col = np.clip(col + band[..., None] * 34, 0, 255)
    arr = np.zeros((h, w, 4), dtype=np.float64)
    arr[..., :3] = col
    arr[..., 3] = m * 255
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def gradient_bg(center, edge):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
    cx, cy = W * 0.5, H * 0.45
    d = np.sqrt(((xx - cx) / (W * 0.62)) ** 2 + ((yy - cy) / (H * 0.62)) ** 2)
    t = np.clip(d, 0, 1) ** 1.25
    c0 = np.array(center, dtype=np.float64)
    c1 = np.array(edge, dtype=np.float64)
    arr = c0[None, None, :] * (1 - t[..., None]) + c1[None, None, :] * t[..., None]
    # 顶部/侧边轻雾光，增加丝绒明暗层次
    sheen = np.exp(-(((xx - W * 0.28) / (W * 0.36)) ** 2 + ((yy - H * 0.12) / (H * 0.35)) ** 2))
    arr += sheen[..., None] * 18
    rng = np.random.default_rng(20261216)
    arr += rng.normal(0, 1.3, (H, W, 1))
    # 中央徽标托底：同色系柔和压暗（非色块）
    core = np.exp(-(((xx - W * 0.5) / (W * 0.26)) ** 2 + ((yy - H * 0.49) / (H * 0.27)) ** 2))
    arr *= (1 - 0.16 * core)[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def rr_alpha(canvas_size, radius):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, W - 1, H - 1), radius=radius, fill=255)
    return m


def draw_art_deco(im, pal):
    d = ImageDraw.Draw(im, "RGBA")
    accent = pal["accent"]

    # ---------- 1. 底纹：大菱格 + 细金线 + 交点小钻 ----------
    S = 150 * SS      # 菱格间距
    c1, c2 = 172 * SS, H // 2
    # 大面积同色系明暗菱格（非常克制）
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay, "RGBA")
    n = 8
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            cx = c1 + (i - j) * S
            cy = c2 + (i + j) * S // 2
            # 菱形顶点（宽 S, 高 S*1.0）
            pts = [(cx, cy - S * 0.78), (cx + S * 0.78, cy), (cx, cy + S * 0.78), (cx - S * 0.78, cy)]
            fill = (255, 255, 255, 10) if (i + j) % 2 == 0 else (0, 0, 0, 12)
            od.polygon(pts, fill=fill)
    im.alpha_composite(overlay)

    # 45° 细金线菱格
    line_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(line_layer, "RGBA")
    step = 150 * SS
    for off in range(-H, W + H, step):
        ld.line([(off, 0), (off + H, H)], fill=(238, 206, 148, 34), width=max(1, SS))
        ld.line([(off, 0), (off - H, H)], fill=(238, 206, 148, 34), width=max(1, SS))
    im.alpha_composite(line_layer)

    # 金线交点小菱形
    dots = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dots, "RGBA")
    for i in range(-10, 11):
        for j in range(-10, 11):
            # 两族斜线 x+y 和 x-y 交点
            pass
    # 直接按格点阵生成交点（x 步长 150*SS，y 步长 150*SS/2）
    for ix in range(-8, 14):
        for iy in range(-8, 18):
            px = ix * step
            py = iy * step // 2
            if 0 <= px < W and 0 <= py < H and (ix + iy) % 2 == 0:
                r = 4.2 * SS
                dd.polygon([(px, py - r), (px + r, py), (px, py + r), (px - r, py)], fill=(242, 212, 158, 95))
    im.alpha_composite(dots)

    # ---------- 2. 外框：香槟金双层线 + 象牙内细线 + 切角 ----------
    m1 = 20 * SS
    d.rounded_rectangle((m1, m1, W - 1 - m1, H - 1 - m1), radius=26 * SS, outline=(240, 206, 148, 235), width=max(2, int(2.2 * SS)))
    m2 = 28 * SS
    d.rounded_rectangle((m2, m2, W - 1 - m2, H - 1 - m2), radius=21 * SS, outline=(250, 232, 194, 150), width=max(1, int(1.0 * SS)))
    m3 = 36 * SS
    d.rounded_rectangle((m3, m3, W - 1 - m3, H - 1 - m3), radius=16 * SS, outline=(232, 192, 126, 210), width=max(1, int(1.6 * SS)))

    # ---------- 3. 四角 Art Deco 扇形 ----------
    def corner_fan(cx, cy, sx, sy):
        # sx, sy 指向牌内方向（1/-1）
        fan = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        fd = ImageDraw.Draw(fan, "RGBA")
        # 扇形圆心位于边框角点，向牌内展开
        ox, oy = cx + sx * 30 * SS, cy + sy * 30 * SS
        for k, r in enumerate([44, 58, 72, 86]):
            rr = r * SS
            col = (244, 214, 158, 200 - k * 26) if k % 2 == 0 else (250, 234, 202, 120)
            # 画四分之一圆弧
            bbox = (ox - rr if sx > 0 else ox - rr, oy - rr if sy > 0 else oy - rr,
                    ox + rr, oy + rr)
            fd.arc(bbox, start=0, end=360, fill=col, width=max(1, int(1.4 * SS)))
        # 只保留角落区域（用方形裁切，使弧线自然藏在角落）
        mask = Image.new("L", (W, H), 0)
        md = ImageDraw.Draw(mask)
        x0, x1 = (cx, cx + 122 * SS) if sx > 0 else (cx - 122 * SS, cx)
        y0, y1 = (cy, cy + 122 * SS) if sy > 0 else (cy - 122 * SS, cy)
        md.rectangle((x0, y0, x1, y1), fill=255)
        fan.putalpha(Image.composite(fan.getchannel("A"), Image.new("L", (W, H), 0), mask))
        # 顶点金钻
        fx = cx + sx * 42 * SS
        fy = cy + sy * 42 * SS
        fan2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        f2 = ImageDraw.Draw(fan2, "RGBA")
        r = 8 * SS
        f2.polygon([(fx, fy - r), (fx + r, fy), (fx, fy + r), (fx - r, fy)], fill=(248, 222, 170, 235))
        r2 = 4 * SS
        f2.polygon([(fx, fy - r2), (fx + r2, fy), (fx, fy + r2), (fx - r2, fy)], fill=(120, 78, 40, 200))
        fan.alpha_composite(fan2)
        return fan

    im.alpha_composite(corner_fan(0, 0, 1, 1))
    im.alpha_composite(corner_fan(W - 1, 0, -1, 1))
    im.alpha_composite(corner_fan(0, H - 1, 1, -1))
    im.alpha_composite(corner_fan(W - 1, H - 1, -1, -1))

    # 边框中点菱形装饰
    def mid_diamond(cx, cy, r=9 * SS):
        dl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        x = ImageDraw.Draw(dl, "RGBA")
        x.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=(244, 214, 160, 245))
        rr = r * 0.45
        x.polygon([(cx, cy - rr), (cx + rr, cy), (cx, cy + rr), (cx - rr, cy)], fill=(44, 24, 14, 210))
        return dl

    im.alpha_composite(mid_diamond(W // 2, m1, 10 * SS))
    im.alpha_composite(mid_diamond(W // 2, H - 1 - m1, 10 * SS))
    im.alpha_composite(mid_diamond(m1, H // 2, 10 * SS))
    im.alpha_composite(mid_diamond(W - 1 - m1, H // 2, 10 * SS))

    # ---------- 4. 中央细金环 ----------
    ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring, "RGBA")
    ccx, ccy = W // 2, int(H * 0.46)
    R1 = 188 * SS
    rd.ellipse((ccx - R1, ccy - R1, ccx + R1, ccy + R1), outline=(240, 208, 150, 125), width=max(1, int(1.6 * SS)))
    R2 = 198 * SS
    rd.ellipse((ccx - R2, ccy - R2, ccx + R2, ccy + R2), outline=(250, 232, 196, 70), width=max(1, SS))
    im.alpha_composite(ring)


def text_mask(text, font_path, size, index=0, spacing=0):
    font = ImageFont.truetype(font_path, size)
    try:
        font = ImageFont.truetype(font_path, size, index=index)
    except Exception:
        pass
    dummy = Image.new("L", (8, 8))
    dd = ImageDraw.Draw(dummy)
    if spacing == 0:
        bbox = dd.textbbox((0, 0), text, font=font)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        m = Image.new("L", (w + 8, h + 8), 0)
        ImageDraw.Draw(m).text((4 - bbox[0], 4 - bbox[1]), text, font=font, fill=255)
    else:
        # 逐字排版并计算总宽
        ws = [dd.textbbox((0, 0), ch, font=font) for ch in text]
        widths = [b[2] - b[0] for b in ws]
        inks = [b[3] - b[1] for b in ws]
        asc = dd.textbbox((0, 0), text, font=font)
        total = sum(widths) + spacing * (len(text) - 1)
        h = asc[3] - asc[1]
        m = Image.new("L", (total + 16, h + 16), 0)
        md = ImageDraw.Draw(m)
        cx = 8
        for ch, bw, b in zip(text, widths, ws):
            md.text((cx - b[0], 8 - asc[1]), ch, font=font, fill=255)
            cx += bw + spacing
    return m


def paste_gold(im, mask, x, y, outline=2, shadow=True):
    """贴金属金字：带暖棕描边与柔和投影。"""
    w, h = mask.size
    layer = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        sh.paste((0, 0, 0, 150), (10 + 2, 10 + 5), mask.filter(ImageFilter.GaussianBlur(3)))
        layer.alpha_composite(sh)
    if outline > 0:
        # 描边：用膨胀蒙版
        dil = mask.filter(ImageFilter.MaxFilter(outline * 2 + 1))
        st = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0))
        st.paste((52, 28, 12, 210), (10, 10), dil)
        layer.alpha_composite(st)
    gm = gold_gradient_mask(mask, w, h)
    layer.alpha_composite(gm, (10, 10))
    im.alpha_composite(layer, (int(x - 10), int(y - 10)))


def draw_crown_mask(w_px, h_px):
    """简洁 Art Deco 五尖皇冠蒙版（白底黑图）。"""
    m = Image.new("L", (w_px, h_px), 0)
    d = ImageDraw.Draw(m)
    w, h = w_px, h_px
    # 皇冠主体（底部圆弧带 + 5 个尖角）
    base_y = h * 0.86
    top_y = h * 0.30
    pts = [
        (w * 0.08, base_y - h * 0.16),
        (w * 0.13, h * 0.34),
        (w * 0.30, h * 0.55),
        (w * 0.50, top_y - h * 0.10),
        (w * 0.70, h * 0.55),
        (w * 0.87, h * 0.34),
        (w * 0.92, base_y - h * 0.16),
    ]
    d.polygon(pts, fill=255)
    # 底部弧带
    band_top = base_y - h * 0.13
    band_h = h * 0.22
    d.rounded_rectangle((w * 0.10, band_top, w * 0.90, band_top + band_h), radius=int(band_h * 0.45), fill=255)
    # 尖顶圆珠
    for cx, cy, r in [(w * 0.13, h * 0.30, h * 0.085), (w * 0.50, top_y - h * 0.13, h * 0.105),
                      (w * 0.87, h * 0.30, h * 0.085)]:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    # 中间两颗小圆珠
    for cx, cy, r in [(w * 0.31, h * 0.47, h * 0.05), (w * 0.69, h * 0.47, h * 0.05)]:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    # 镂空宝石孔
    for cx, cy, r in [(w * 0.30, h * 0.69, h * 0.045), (w * 0.50, h * 0.65, h * 0.06), (w * 0.70, h * 0.69, h * 0.045)]:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=0)
    return m


def draw_spade_mask(w_px, h_px):
    """清晰矢量黑桃蒙版：顶叶 + 两瓣 + 底座。"""
    m = Image.new("L", (w_px, h_px), 0)
    d = ImageDraw.Draw(m)
    w, h = w_px, h_px
    # 顶部三角叶 + 圆弧过渡
    d.polygon([(w * 0.5, h * 0.03), (w * 0.86, h * 0.58), (w * 0.14, h * 0.58)], fill=255)
    # 左右两瓣圆
    r = w * 0.225
    for cx in (w * 0.5 - w * 0.195, w * 0.5 + w * 0.195):
        cy = h * 0.58
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    # 底座柄（收腰向外展开）
    d.polygon([(w * 0.5, h * 0.60), (w * 0.455, h * 0.80), (w * 0.28, h * 0.96),
               (w * 0.72, h * 0.96), (w * 0.545, h * 0.80)], fill=255)
    # 底座圆弧收边
    d.ellipse((w * 0.27, h * 0.88, w * 0.73, h * 0.99), fill=255)
    return m


def render_back(key, pal):
    im = gradient_bg(pal["center"], pal["edge"])
    draw_art_deco(im, pal)
    # 色调统一到 600x828 设计坐标
    cx = W // 2

    # 皇冠（略收小更精致）
    cw_, ch_ = int(108 * SS), int(72 * SS)
    cm = draw_crown_mask(cw_, ch_)
    crown_y = int(226 * SS)
    paste_gold(im, cm, cx - cw_ // 2, crown_y, outline=2, shadow=True)

    # NG 大字（Futura Bold，几何 Art Deco 字形与边框统一）
    ng_mask = text_mask("NG", FUTURA, int(198 * SS), index=2, spacing=int(4 * SS))
    nw, nh = ng_mask.size
    ng_x = cx - nw // 2
    ng_y = int(300 * SS)
    paste_gold(im, ng_mask, ng_x, ng_y, outline=3, shadow=True)

    # POKER：同族 Futura Bold，加宽字距，左右细金线 + 小钻齐平
    pk_mask = text_mask("POKER", FUTURA, int(36 * SS), index=2, spacing=int(12 * SS))
    pw, ph = pk_mask.size
    pk_y = int(536 * SS)
    # 取 POKER 字形实际视觉中心，左右对称拉线
    pk_cy = pk_y + ph // 2
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay, "RGBA")
    gap = 16 * SS
    half_p = pw // 2 + gap
    r = 7 * SS
    x0_left, x1_left = cx - 152 * SS, cx - half_p
    x0_right, x1_right = cx + half_p, cx + 152 * SS
    for (a, b) in [(x0_left, x1_left), (x0_right, x1_right)]:
        ld.line((a, pk_cy, b, pk_cy), fill=(244, 214, 158, 205), width=max(1, int(1.6 * SS)))
    for fx in (x0_left, x0_right):
        ld.polygon([(fx, pk_cy - r), (fx + r, pk_cy), (fx, pk_cy + r), (fx - r, pk_cy)], fill=(244, 214, 158, 235))
    im.alpha_composite(lay)
    paste_gold(im, pk_mask, cx - pw // 2, pk_y, outline=1, shadow=True)

    # 黑桃（自绘矢量）
    sp_w, sp_h = int(46 * SS), int(58 * SS)
    sp_mask = draw_spade_mask(sp_w, sp_h)
    paste_gold(im, sp_mask, cx - sp_w // 2, int(606 * SS), outline=2, shadow=True)

    # 圆角裁切
    im.putalpha(rr_alpha((W, H), 22 * SS))
    im = im.resize((OUT_W, OUT_H), Image.LANCZOS)
    return im


def main():
    os.makedirs(PREV, exist_ok=True)
    imgs = {}
    for key, pal in PALETTES.items():
        im = render_back(key, pal)
        path = os.path.join(HERE, f"vector_{key}.png")
        im.save(path)
        imgs[key] = im
        print("saved", path)

    # 三套预览图
    sw, sh_ = 300, 414
    gap = 60
    sheet_w = 3 * sw + 2 * gap + 2 * 80
    sheet_h = sh_ + 2 * 70 + 46
    yy, xx = np.mgrid[0:sheet_h, 0:sheet_w].astype(np.float64)
    gl = np.exp(-(((xx - sheet_w / 2) / (sheet_w * 0.55)) ** 2 + ((yy - sheet_h / 2) / (sheet_h * 0.7)) ** 2))
    arr = np.zeros((sheet_h, sheet_w, 3))
    arr[..., 0] = 14 + gl * 34
    arr[..., 1] = 8 + gl * 7
    arr[..., 2] = 10 + gl * 9
    sheet = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    from PIL import Image as _I
    def gold_label(txt):
        # 复用简单文字：用辅助函数
        from compose_effect import gold_text_layer
        t = gold_text_layer(360, 38, txt, 24, spacing=2, top=(250, 236, 208), bot=(216, 168, 100), shadow=False, stroke_w=0)
        return t.crop(t.getbbox())

    for i, key in enumerate(["sapphire", "ruby", "emerald"]):
        card = imgs[key].resize((sw, sh_), Image.LANCZOS)
        x = 80 + i * (sw + gap)
        y = 70
        shd = Image.new("RGBA", (sheet_w, sheet_h), (0, 0, 0, 0))
        ImageDraw.Draw(shd).rounded_rectangle((x + 2, y + 8, x + sw - 2, y + sh_ + 14), radius=24, fill=(0, 0, 0, 190))
        sheet.alpha_composite(shd.filter(ImageFilter.GaussianBlur(12)))
        sheet.alpha_composite(card, (x, y))
        d = ImageDraw.Draw(sheet)
        d.rounded_rectangle((x, y, x + sw - 1, y + sh_ - 1), radius=22, outline=(168, 126, 76, 160), width=2)
        lab = gold_label(PALETTES[key]["name"])
        sheet.alpha_composite(lab, (x + (sw - lab.width) // 2, y + sh_ + 22))
    sheet.convert("RGB").save(os.path.join(PREV, "02-牌背三套.png"), quality=95)
    print("saved sheet")


if __name__ == "__main__":
    main()