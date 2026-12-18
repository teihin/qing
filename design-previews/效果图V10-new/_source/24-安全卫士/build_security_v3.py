# -*- coding: utf-8 -*-
"""V10 安全卫士 v3：大厅红黑霓虹底色 + 3D 祖母绿安全盾牌。"""
import os, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

ROOT = "/Volumes/SSD/qing"
OUT = os.path.join(ROOT, "design-previews/效果图V10-new/24-安全卫士")
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/24-安全卫士")
SHIELD = os.path.join(SRC, "art/shield_green_cut.png")
BG_SRC = "/Users/yy/Library/Application Support/Doubao/ClipboardTemp/d2cd8348-de3f-4885-9c56-fcf83b360de0.png"
K = 2
W, H = 750, 1624
F_W3 = ("/System/Library/Fonts/Hiragino Sans GB.ttc", 1)
F_W6 = ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2)

GOLD = [(255, 246, 224), (250, 218, 166), (214, 156, 88)]
IVORY = [(255, 250, 240), (255, 230, 192), (226, 168, 104)]
RUBY = [(255, 92, 100), (223, 36, 50), (150, 14, 24)]


def font(spec, size):
    return ImageFont.truetype(spec[0], int(round(size * K)), index=spec[1])


def vgrad_img(w, h, stops):
    im = Image.new("RGB", (1, h))
    px = im.load()
    for y in range(h):
        t = y / (h - 1) if h > 1 else 0
        if len(stops) == 2:
            a, b, u = stops[0], stops[1], t
        else:
            if t < 0.5:
                a, b, u = stops[0], stops[1], t / 0.5
            else:
                a, b, u = stops[1], stops[2], (t - 0.5) / 0.5
        px[0, y] = tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3))
    return im.resize((w, h), Image.BILINEAR).convert("RGBA")


def hgrad_img(w, h, stops):
    im = Image.new("RGB", (w, 1))
    px = im.load()
    for x in range(w):
        t = x / (w - 1) if w > 1 else 0
        if len(stops) == 2:
            a, b, u = stops[0], stops[1], t
        else:
            if t < 0.5:
                a, b, u = stops[0], stops[1], t / 0.5
            else:
                a, b, u = stops[1], stops[2], (t - 0.5) / 0.5
        px[x, 0] = tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3))
    return im.resize((w, h), Image.BILINEAR).convert("RGBA")


def rrect(draw, box, r, fill=None, outline=None, width=1):
    x0, y0, x1, y1 = [v * K for v in box]
    draw.rounded_rectangle([x0, y0, x1, y1], radius=r * K, fill=fill, outline=outline, width=max(1, int(round(width * K))))


def rrect_grad(canvas, box, r, stops, alpha=255, vertical=True, outline=None, ow=1.0, glow=None):
    if glow:
        gl = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        gd.rounded_rectangle([v * K for v in box], radius=r * K, fill=glow[0] + (glow[1],))
        gl = gl.filter(ImageFilter.GaussianBlur(glow[2] * K / 2))
        canvas.alpha_composite(gl)
    m = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([v * K for v in box], radius=r * K, fill=255)
    g = vgrad_img(canvas.size[0], canvas.size[1], stops) if vertical else hgrad_img(canvas.size[0], canvas.size[1], stops)
    g.putalpha(m.point(lambda v: int(v * alpha / 255)))
    canvas.alpha_composite(g)
    if outline:
        d = ImageDraw.Draw(canvas)
        d.rounded_rectangle([v * K for v in box], radius=r * K, outline=outline, width=max(1, int(ow * K)))


def text_grad(canvas, text, x, y, size, spec=F_W6, stops=GOLD, align="left", tracking=0, outline=(50, 12, 12, 190), bold_outline=True):
    f = font(spec, size)
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    adv = [tmp.textlength(c, font=f) for c in text]
    total = sum(adv) + tracking * K * (len(text) - 1)
    if align == "center":
        x = x - total / K / 2
    elif align == "right":
        x = x - total / K
    mask = Image.new("L", canvas.size, 0)
    md = ImageDraw.Draw(mask)
    cur = int(x * K)
    for c, a in zip(text, adv):
        md.text((cur, int(y * K)), c, font=f, fill=255, anchor="la")
        cur += a + tracking * K
    if outline:
        om = mask.filter(ImageFilter.MaxFilter(5 if bold_outline else 3))
        oc = Image.new("RGBA", canvas.size, outline)
        oc.putalpha(om.point(lambda v: int(v * outline[3] / 255)))
        canvas.alpha_composite(oc)
    g = vgrad_img(canvas.size[0], canvas.size[1], stops)
    g.putalpha(mask)
    canvas.alpha_composite(g)
    return total / K


def text_plain(canvas, text, x, y, size, spec=F_W3, color=(240, 224, 206, 255), align="left", tracking=0, shadow=None):
    f = font(spec, size)
    d = ImageDraw.Draw(canvas)
    anchor = "ma" if align == "center" else ("ra" if align == "right" else "la")
    if shadow:
        d.text((x * K + 1.5, y * K + 2), text, font=f, fill=shadow, anchor=anchor)
    if tracking:
        tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        adv = [tmp.textlength(c, font=f) for c in text]
        total = sum(adv) + tracking * K * (len(text) - 1)
        cur = x * K - (total / 2 if align == "center" else (total if align == "right" else 0))
        for c, a in zip(text, adv):
            d.text((cur, y * K), c, font=f, fill=color, anchor="la")
            cur += a + tracking * K
    else:
        d.text((x * K, y * K), text, font=f, fill=color, anchor=anchor)


def paste_shield(canvas, cx, cy, size, glow=True, glow_strength=1.0):
    art = Image.open(SHIELD).convert("RGBA")
    px = int(size * K)
    art = art.resize((px, px), Image.LANCZOS)
    # 略微提亮，使其在黑玻璃上更通透
    rgb = ImageEnhance.Brightness(art.convert("RGB")).enhance(1.06)
    r, g, b = rgb.split()
    a = art.getchannel("A")
    art = Image.merge("RGBA", (r, g, b, a))
    x = int(cx * K - px / 2)
    y = int(cy * K - px / 2)
    if glow:
        gl = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        gd.ellipse([(cx - size * 0.38) * K, (cy - size * 0.42) * K, (cx + size * 0.38) * K, (cy + size * 0.40) * K],
                   fill=(34, 198, 132, int(120 * glow_strength)))
        gl = gl.filter(ImageFilter.GaussianBlur(size * 0.16 * K))
        canvas.alpha_composite(gl)
    canvas.alpha_composite(art, (x, y))


def arc_glow(canvas, cx, cy, rx, ry, start, end, color=(255, 52, 64), width=3, alpha=210, blur=10, glow_alpha=150):
    for phase in range(2):
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        bb = [(cx - rx) * K, (cy - ry) * K, (cx + rx) * K, (cy + ry) * K]
        if phase == 1:
            d.arc(bb, start, end, fill=color + (int(glow_alpha * alpha / 255),), width=max(1, int((width + 1.5) * K)))
            layer = layer.filter(ImageFilter.GaussianBlur(blur * K / 2))
            canvas.alpha_composite(layer)
        else:
            # 先柔光
            d.arc(bb, start, end, fill=color + (glow_alpha,), width=max(1, int((width + 2) * K)))
            layer = layer.filter(ImageFilter.GaussianBlur(blur * K / 2))
            canvas.alpha_composite(layer)
            # 再亮芯
            layer2 = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            d2 = ImageDraw.Draw(layer2)
            d2.arc(bb, start, end, fill=(255, 148, 132, alpha), width=max(1, int(width * K)))
            canvas.alpha_composite(layer2)


def main_canvas():
    bg = Image.open(BG_SRC).convert("RGB").crop((11, 13, 761, 1637)).resize((W * K, H * K), Image.LANCZOS).convert("RGBA")
    # 比上一版略提亮压暗层，让牌桌透出一点，但不抢弹窗
    dark = Image.new("RGBA", bg.size, (5, 2, 3, 138))
    bg.alpha_composite(dark)
    return bg


PANEL = (63, 384, 687, 1122)


def draw_panel(canvas):
    box = PANEL
    # 外层红霓虹扩散 + 暗影
    for color, alpha, blur, grow in [((120, 10, 16), 170, 34, 5), ((255, 40, 54), 105, 22, 2), ((255, 60, 70), 65, 10, 0)]:
        gl = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        gd.rounded_rectangle([(box[0] - grow) * K, (box[1] - grow) * K, (box[2] + grow) * K, (box[3] + grow) * K],
                             radius=(27 + grow) * K, fill=color + (alpha,))
        gl = gl.filter(ImageFilter.GaussianBlur(blur * K / 2))
        canvas.alpha_composite(gl)
    # 主体黑玻璃（更接近大厅房间卡的近黑底 + 红霓虹）
    rrect_grad(canvas, box, 26, [(24, 11, 14), (14, 8, 11), (7, 4, 6)], alpha=252)
    # 面板内裁切蒙版
    pm = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(pm).rounded_rectangle([v * K for v in box], radius=26 * K, fill=255)
    # 顶部柔和红霓虹弧光（裁切在面板内）
    for color, width, alpha, blur in [((255, 44, 58), 4, 155, 18), ((255, 150, 130), 1.6, 170, 4)]:
        lay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        ld.arc([(375 - 320) * K, (412 - 118) * K, (375 + 320) * K, (412 + 118) * K], 202, 338,
               fill=color + (alpha,), width=max(1, int(width * K)))
        if blur:
            lay = lay.filter(ImageFilter.GaussianBlur(blur * K / 2))
        lay = Image.composite(lay, Image.new("RGBA", canvas.size, (0, 0, 0, 0)), pm)
        canvas.alpha_composite(lay)
    # 顶部中央柔和红晕（让标题区有大厅式红气氛但不发褐）
    for cx, cy, rx, ry, color, alpha, blur in [(375, 470, 240, 120, (224, 30, 46), 70, 48),
                                                (532, 606, 130, 120, (34, 196, 132), 30, 34)]:
        gl = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(gl).ellipse([(cx - rx) * K, (cy - ry) * K, (cx + rx) * K, (cy + ry) * K], fill=color + (alpha,))
        gl = gl.filter(ImageFilter.GaussianBlur(blur * K / 2))
        gl = Image.composite(gl, Image.new("RGBA", canvas.size, (0, 0, 0, 0)), pm)
        canvas.alpha_composite(gl)
    # 底部两侧淡红反光
    for cx, cy, rx, ry in [(130, 1085, 150, 80), (620, 1085, 150, 80)]:
        gl = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(gl).ellipse([(cx - rx) * K, (cy - ry) * K, (cx + rx) * K, (cy + ry) * K], fill=(190, 22, 34, 34))
        gl = gl.filter(ImageFilter.GaussianBlur(28 * K / 2))
        gl = Image.composite(gl, Image.new("RGBA", canvas.size, (0, 0, 0, 0)), pm)
        canvas.alpha_composite(gl)
    d = ImageDraw.Draw(canvas)
    x0, y0, x1, y1 = [v * K for v in box]
    # 外亮红边 + 内金细线
    d.rounded_rectangle([x0, y0, x1, y1], radius=26 * K, outline=(240, 62, 72, 232), width=max(1, int(1.6 * K)))
    d.rounded_rectangle([x0 + 5 * K, y0 + 5 * K, x1 - 5 * K, y1 - 5 * K], radius=22 * K, outline=(246, 208, 154, 122), width=max(1, int(1.0 * K)))
    # 顶部红金高光
    d.line([((box[0] + 44) * K, (box[1] + 1.9) * K), ((box[2] - 44) * K, (box[1] + 1.9) * K)], fill=(255, 176, 156, 205), width=max(1, int(1.4 * K)))


def draw_tabs(canvas, active):
    box = (87, 412, 655, 494)
    rrect_grad(canvas, box, 14, [(16, 9, 11), (11, 6, 8)], alpha=245, outline=(118, 46, 52, 220), ow=1.1)
    half = (box[2] - box[0]) / 2
    labels = ["安全卫士", "封禁名单"]
    for i, lab in enumerate(labels):
        b = (box[0] + 6 + i * half + (2 if i == 0 else 0), box[1] + 6,
             box[0] + 6 + (i + 1) * half - (2 if i == 1 else 0), box[3] - 6)
        if i == active:
            # 亮红渐变 + 红晕
            rrect_grad(canvas, b, 11, [(236, 72, 82), (176, 22, 36), (102, 9, 18)], vertical=True,
                       outline=(255, 214, 154, 225), ow=1.2, glow=((255, 42, 56), 130, 16))
            # 顶部玻璃高光
            d = ImageDraw.Draw(canvas)
            d.line([((b[0] + 14) * K, (b[1] + 2.2) * K), ((b[2] - 14) * K, (b[1] + 2.2) * K)], fill=(255, 198, 178, 170), width=max(1, int(1.3 * K)))
            text_grad(canvas, lab, (b[0] + b[2]) / 2, b[1] + (b[3] - b[1]) / 2 - 18, 27, F_W6,
                      stops=[(255, 252, 242), (255, 229, 186), (232, 174, 108)], align="center", tracking=1, outline=(70, 14, 14, 210))
        else:
            text_plain(canvas, lab, (b[0] + b[2]) / 2, b[1] + (b[3] - b[1]) / 2 - 17, 27, F_W3, color=(188, 164, 150, 255), align="center")
    # 关闭按钮：黑玻璃 + 红环 + 金 X
    ccx, ccy, cr = 657, 400, 24
    gl = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse([(ccx - cr - 2) * K, (ccy - cr - 2) * K, (ccx + cr + 2) * K, (ccy + cr + 2) * K], fill=(255, 46, 58, 150))
    canvas.alpha_composite(gl.filter(ImageFilter.GaussianBlur(8 * K / 2)))
    d = ImageDraw.Draw(canvas)
    d.ellipse([(ccx - cr) * K, (ccy - cr) * K, (ccx + cr) * K, (ccy + cr) * K], fill=(24, 9, 12, 255), outline=(250, 208, 150, 235), width=max(1, int(1.4 * K)))
    for a, b in (((-1, -1), (1, 1)), ((-1, 1), (1, -1))):
        d.line([((ccx + a[0] * 8) * K, (ccy + a[1] * 8) * K), ((ccx + b[0] * 8) * K, (ccy + b[1] * 8) * K)], fill=(255, 226, 180, 255), width=max(1, int(2.2 * K)))


def feature_badge(canvas, cx, cy, s=38):
    """红金圆角徽章 + 金色对勾。"""
    box = (cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2)
    rrect_grad(canvas, box, 12, [(38, 184, 122), (10, 104, 74)], outline=(252, 224, 174, 225), ow=1.1, glow=((36, 208, 138), 105, 9))
    d = ImageDraw.Draw(canvas)
    p1 = (cx - s * 0.22, cy + 0.01 * s)
    p2 = (cx - s * 0.04, cy + s * 0.18)
    p3 = (cx + s * 0.25, cy - s * 0.16)
    w = max(2, int(s * 0.105 * K))
    d.line([p1[0] * K, p1[1] * K, p2[0] * K, p2[1] * K, p3[0] * K, p3[1] * K], fill=(255, 232, 190, 255), width=w, joint="curve")
    r = w // 2
    for p in (p1, p2, p3):
        d.ellipse([(p[0] * K - r), (p[1] * K - r), (p[0] * K + r), (p[1] * K + r)], fill=(255, 232, 190, 255))


def feature_card(canvas, box, text):
    rrect_grad(canvas, box, 14, [(30, 14, 18), (16, 9, 12)], alpha=245, outline=(196, 54, 62, 130), ow=1.0, glow=((150, 18, 28), 55, 14))
    # 顶部红金细高光
    d = ImageDraw.Draw(canvas)
    d.line([((box[0] + 18) * K, (box[1] + 1.4) * K), ((box[2] - 18) * K, (box[1] + 1.4) * K)], fill=(255, 180, 150, 80), width=max(1, int(1 * K)))
    # 左侧红色小竖条
    d.rounded_rectangle([(box[0] + 1) * K, ((box[1] + 20)) * K, (box[0] + 5) * K, (box[3] - 20) * K], radius=2 * K, fill=(225, 44, 56, 230))
    cy = (box[1] + box[3]) / 2
    feature_badge(canvas, box[0] + 56, cy, 38)
    text_plain(canvas, text, box[0] + 88, cy - 16, 25, F_W6, color=(255, 244, 230, 255))


def stat_card(canvas, box, label, value):
    rrect_grad(canvas, box, 14, [(28, 13, 17), (15, 8, 11)], alpha=245, outline=(228, 70, 78, 155), ow=1.1, glow=((170, 20, 32), 55, 14))
    # 顶部红霓虹线
    arc_glow(canvas, (box[0] + box[2]) / 2, box[1] + 16, (box[2] - box[0]) / 2 - 10, 22, 215, 325,
             color=(255, 52, 62), width=1.6, alpha=180, blur=8, glow_alpha=95)
    text_plain(canvas, label, (box[0] + box[2]) / 2, box[1] + 22, 21, F_W3, color=(232, 204, 174, 255), align="center")
    # 数值红晕
    gl = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse([(box[0] + 60) * K, (box[1] + 56) * K, (box[2] - 60) * K, (box[3] - 10) * K], fill=(255, 70, 62, 70))
    canvas.alpha_composite(gl.filter(ImageFilter.GaussianBlur(16 * K / 2)))
    text_grad(canvas, value, (box[0] + box[2]) / 2, box[1] + 56, 52, F_W6,
              stops=[(255, 250, 235), (255, 214, 152), (240, 130, 86)], align="center", outline=(74, 16, 14, 200))


def build_main_tab():
    c = main_canvas()
    draw_panel(c)
    draw_tabs(c, 0)
    # 标题区
    text_grad(c, "NG·卫士", 100, 518, 58, F_W6, stops=IVORY, tracking=1, outline=(68, 12, 12, 220))
    # 副标题小红盾标
    rrect_grad(c, (101, 592, 129, 618), 8, [(42, 192, 128), (10, 108, 76)], outline=(252, 224, 174, 210), ow=1.0, glow=((40, 210, 140), 90, 8))
    d = ImageDraw.Draw(c)
    d.line([(109 * K, 605 * K), (114 * K, 611 * K), (122 * K, 600 * K)], fill=(255, 234, 194, 255), width=max(1, int(2.2 * K)), joint="curve")
    text_plain(c, "7×24 小时全方位实时防护", 142, 592, 23, F_W3, color=(248, 224, 188, 255))
    # 主视觉盾牌：霓虹拱环 + 生成图
    arc_glow(c, 532, 612, 112, 102, 182, 358, color=(50, 214, 148), width=2.2, alpha=165, blur=14, glow_alpha=105)
    paste_shield(c, 532, 606, 204, glow=True, glow_strength=1.15)
    # 功能四格
    gw, gap = 273, 14
    x0, y0, ch, vgap = 95, 722, 92, 12
    items = ["作弊工具检测", "伙牌检测", "禁止数据采集", "禁用模拟器"]
    for i, t in enumerate(items):
        r, col = divmod(i, 2)
        bx = x0 + col * (gw + gap)
        by = y0 + r * (ch + vgap)
        feature_card(c, (bx, by, bx + gw, by + ch), t)
    sy0, sh = 946, 132
    stat_card(c, (95, sy0, 369, sy0 + sh), "近 30 天封禁人数", "128")
    stat_card(c, (381, sy0, 655, sy0 + sh), "近 3 天封禁人数", "12")
    c.convert("RGB").resize((W, H), Image.LANCZOS).save(os.path.join(OUT, "01-安全卫士-弹窗效果.png"))


def draw_user_icon(canvas, cx, cy, r):
    d = ImageDraw.Draw(canvas)
    # 红金圆框
    d.ellipse([(cx - r - 2) * K, (cy - r - 2) * K, (cx + r + 2) * K, (cy + r + 2) * K], fill=(150, 24, 34, 255))
    d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], fill=(42, 17, 22, 255), outline=(244, 204, 148, 150), width=max(1, int(1 * K)))
    d.ellipse([(cx - r * 0.26) * K, (cy - r * 0.48) * K, (cx + r * 0.26) * K, (cy + r * 0.04) * K], fill=(220, 186, 150, 255))
    d.pieslice([(cx - r * 0.55) * K, (cy + r * 0.02) * K, (cx + r * 0.55) * K, (cy + r * 1.05) * K], 180, 360, fill=(220, 186, 150, 255))


def build_list_tab():
    c = main_canvas()
    draw_panel(c)
    draw_tabs(c, 1)
    text_grad(c, "封禁名单", 100, 524, 38, F_W6, stops=IVORY, tracking=1, outline=(68, 12, 12, 220))
    text_plain(c, "违规账号将视情节封禁 3 天或 30 天", 100, 582, 20, F_W3, color=(232, 204, 178, 255))
    # 实时更新小标
    gl = Image.new("RGBA", c.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse([(542 - 7) * K, (545 - 7) * K, (542 + 7) * K, (545 + 7) * K], fill=(255, 52, 62, 180))
    c.alpha_composite(gl.filter(ImageFilter.GaussianBlur(7 * K / 2)))
    d = ImageDraw.Draw(c)
    d.ellipse([(542 - 3) * K, (545 - 3) * K, (542 + 3) * K, (545 + 3) * K], fill=(255, 100, 100, 255))
    text_plain(c, "名单实时更新", 554, 534, 18, F_W3, color=(226, 196, 172, 255))
    rows = [
        ("玩家***01", "ID: 184***21", "作弊工具检测", "封禁 30 天"),
        ("玩家***27", "ID: 290***08", "伙牌检测", "封禁 30 天"),
        ("玩家***55", "ID: 337***64", "禁用模拟器", "封禁 3 天"),
        ("玩家***82", "ID: 412***19", "禁止数据采集", "封禁 30 天"),
        ("玩家***09", "ID: 526***73", "作弊工具检测", "封禁 3 天"),
    ]
    x0, x1 = 95, 655
    y = 616
    rh, gap = 80, 10
    for i, (name, uid, reason, dur) in enumerate(rows):
        box = (x0, y, x1, y + rh)
        rrect_grad(c, box, 13, [(30, 14, 18), (17, 9, 12)], alpha=245, outline=(196, 54, 62, 118), ow=1.0)
        d = ImageDraw.Draw(c)
        # 左侧红霓虹条
        d.rounded_rectangle([(x0 + 1) * K, (y + 20) * K, (x0 + 5) * K, (y + rh - 20) * K], radius=2 * K, fill=(232, 48, 60, 235))
        cy = y + rh / 2
        draw_user_icon(c, x0 + 44, cy, 24)
        text_plain(c, name, x0 + 80, cy - 21, 22, F_W6, color=(255, 242, 226, 255))
        text_plain(c, uid, x0 + 80, cy + 4, 16, F_W3, color=(181, 154, 136, 255))
        # 原因胶囊：亮红描边 + 暗红玻璃
        rw = 148
        rx0 = x0 + 230
        rb = (rx0, cy - 17, rx0 + rw, cy + 17)
        rrect_grad(c, rb, 17, [(92, 20, 27), (58, 13, 19)], outline=(236, 84, 90, 210), ow=1.0)
        text_plain(c, reason, rx0 + rw / 2, cy - 12, 18, F_W3, color=(255, 200, 188, 255), align="center")
        text_plain(c, dur, x1 - 22, cy - 14, 21, F_W6, color=(255, 218, 160, 255), align="right")
        y += rh + gap
    c.convert("RGB").resize((W, H), Image.LANCZOS).save(os.path.join(OUT, "02-封禁名单-弹窗效果.png"))


def build_icon_board():
    BW, BH = 900, 560
    K2 = 2
    img = Image.new("RGBA", (BW * K2, BH * K2), (0, 0, 0, 0))
    bg = vgrad_img(BW * K2, BH * K2, [(38, 12, 17), (17, 7, 10)])
    img.alpha_composite(bg)
    # 红霓虹氛围光
    for cx, cy, rx, ry, col, a in [(205, 265, 230, 210, (26, 190, 126), 72), (760, 120, 260, 160, (232, 36, 48), 38)]:
        gl = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(gl).ellipse([(cx - rx) * K2, (cy - ry) * K2, (cx + rx) * K2, (cy + ry) * K2], fill=col + (a,))
        gl = gl.filter(ImageFilter.GaussianBlur(60 * K2 / 2))
        img.alpha_composite(gl)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([12 * K2, 12 * K2, (BW - 12) * K2, (BH - 12) * K2], radius=18 * K2, outline=(240, 62, 70, 185), width=2 * K2)
    d.rounded_rectangle([18 * K2, 18 * K2, (BW - 18) * K2, (BH - 18) * K2], radius=14 * K2, outline=(246, 208, 154, 105), width=1 * K2)
    # 左侧大盾（生成图 + 红晕）
    paste_shield(img, 205, 265, 300, glow=True, glow_strength=1.0)
    f = ImageFont.truetype(F_W6[0], 34 * K2, index=F_W6[1])
    text_grad(img, "安全卫士 · 盾牌图标", 372, 66, 34, F_W6, stops=GOLD, outline=(50, 10, 10, 200))
    f2 = ImageFont.truetype(F_W3[0], 18 * K2, index=F_W3[1])
    d.text((372 * K2, 126 * K2), "3D 祖母绿盾牌 + 香槟金浮雕外框，对齐大厅红黑金调性", font=f2, fill=(236, 210, 184, 255))
    d.text((372 * K2, 158 * K2), "右下角入口建议 88×100 触控热区，叠加轻量翠绿呼吸光", font=f2, fill=(212, 182, 158, 255))
    # 多尺寸（同一生成图）
    sizes = [(124, "124"), (96, "96"), (68, "68"), (46, "46")]
    x = 382
    for sz, lab in sizes:
        art = Image.open(SHIELD).convert("RGBA")
        px = int(sz * K2)
        art = art.resize((px, px), Image.LANCZOS)
        # 红晕
        gl = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(gl).ellipse([(x - 8) * K2, (360 - sz / 2 - 6) * K2, (x + sz + 8) * K2, (360 + sz / 2 + 8) * K2], fill=(40, 204, 138, 105))
        img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(14 * K2 / 2)))
        img.alpha_composite(art, (int(x * K2), int((360 - sz / 2) * K2)))
        f3 = ImageFont.truetype(F_W3[0], 15 * K2, index=F_W3[1])
        tw = d.textlength(lab + " px", font=f3)
        d.text((int((x + sz / 2) * K2 - tw / 2), 458 * K2), lab + " px", font=f3, fill=(224, 196, 170, 255))
        x += sz + 42
    f4 = ImageFont.truetype(F_W3[0], 16 * K2, index=F_W3[1])
    d.text((372 * K2, 508 * K2), "素材：3D 渲染透明底 PNG｜主色：祖母绿 / 香槟金 / 黑曜石", font=f4, fill=(206, 178, 154, 255))
    img.convert("RGB").resize((BW, BH), Image.LANCZOS).save(os.path.join(OUT, "03-盾牌图标-规格.png"))


def draw_shield_on_table():
    bg = Image.open(BG_SRC).convert("RGB").crop((11, 13, 761, 1637)).resize((W * K, H * K), Image.LANCZOS).convert("RGBA")
    paste_shield(bg, 698, 1426, 90, glow=True, glow_strength=0.85)
    bg.convert("RGB").resize((W, H), Image.LANCZOS).save(os.path.join(OUT, "04-实机落位-右下角盾牌.png"))


def save_icon_png():
    art = Image.open(SHIELD).convert("RGBA").resize((512, 512), Image.LANCZOS)
    art.save(os.path.join(OUT, "05-盾牌图标-透明底@2x.png"))


if __name__ == "__main__":
    build_main_tab()
    build_list_tab()
    build_icon_board()
    draw_shield_on_table()
    save_icon_png()
    print("done v2")
