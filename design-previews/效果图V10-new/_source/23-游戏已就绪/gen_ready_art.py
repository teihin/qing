# -*- coding: utf-8 -*-
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = "/Volumes/SSD/qing/design-previews/效果图V10-new/23-游戏已就绪"
S = 2
W, H = 434*S, 145*S
F_HEI = "/System/Library/Fonts/Hiragino Sans GB.ttc"
F_SONG = "/System/Library/Fonts/Supplemental/Songti.ttc"
GOLD = [(252, 242, 222), (226, 200, 152), (178, 140, 84)]


def grad(stops):
    im = Image.new("RGB", (1, H))
    px = im.load()
    for y in range(H):
        t = y/(H-1)
        if t < 0.5:
            a, b, u = stops[0], stops[1], t/0.5
        else:
            a, b, u = stops[1], stops[2], (t-0.5)/0.5
        px[0, y] = tuple(int(a[i]+(b[i]-a[i])*u) for i in range(3))
    return im.resize((W, H), Image.BILINEAR).convert("RGBA")


def layout(text, font, tracking, draw):
    adv = [draw.textlength(c, font=font) for c in text]
    total = sum(adv) + tracking*(len(text)-1)
    return adv, total


def render_text(text, font, tracking, stops, outline=(38, 20, 12, 175), stroke=5, x_center=None, dy=0):
    """独立图层渲染文字，返回 (rgba, width, left_x)"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    adv, total = layout(text, font, tracking, d)
    x = (W-total)/2 if x_center is None else x_center - total/2
    left = x
    asc, desc = font.getmetrics()
    y = (H-(asc+desc))/2 + dy
    m = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(m)
    for c, a in zip(text, adv):
        md.text((x, y), c, font=font, fill=255)
        x += a + tracking
    if outline:
        om = m.filter(ImageFilter.MaxFilter(stroke))
        oc = Image.new("RGBA", (W, H), outline)
        oc.putalpha(om.point(lambda v: int(v*outline[3]/255)))
        lay.alpha_composite(oc)
    g = grad(stops)
    g.putalpha(m)
    lay.alpha_composite(g)
    return lay, total, left


def hair(d, x0, x1, y, c, w=2):
    d.line([(x0, y), (x1, y)], fill=c, width=w)


def diamond(d, cx, cy, r, c):
    d.polygon([(cx, cy-r), (cx+r, cy), (cx, cy+r), (cx-r, cy)], fill=c)


LINE = (212, 183, 133, 220)


def opt_a():
    """极简：单行金字，两侧细线收口，无徽标无钻"""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(F_HEI, 82, index=2)
    lay, tw, left = render_text("游戏已就绪", font, 14, GOLD)
    img.alpha_composite(lay)
    cy = H/2
    right = left + tw
    hair(d, 12, left-46, cy, LINE)
    diamond(d, left-30, cy, 7, LINE)
    diamond(d, right+30, cy, 7, LINE)
    hair(d, right+46, W-12, cy, LINE)
    return img


def opt_b():
    """保留 BF 小标，细竖线分隔，无星芒"""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fb = ImageFont.truetype(F_SONG, 60, index=1)
    ft = ImageFont.truetype(F_HEI, 68, index=2)
    lay_t, tw, left_t = render_text("游戏已就绪", ft, 10, GOLD)
    bfw = d.textlength("BF", font=fb)
    gap = 52
    total = bfw + gap + tw
    x0 = (W-total)/2
    cy = H/2
    # BF
    m = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(m)
    asc, desc = fb.getmetrics()
    yb = (H-(asc+desc))/2
    md.text((x0, yb), "BF", font=fb, fill=255)
    om = m.filter(ImageFilter.MaxFilter(5))
    oc = Image.new("RGBA", (W, H), (38, 20, 12, 170)); oc.putalpha(om.point(lambda v: int(v*170/255)))
    img.alpha_composite(oc)
    g = grad(GOLD); g.putalpha(m); img.alpha_composite(g)
    # 分隔线
    xd = x0 + bfw + gap/2
    d.line([(xd, cy-30), (xd, cy+30)], fill=LINE, width=2)
    # 正文平移到右侧
    shift = int((x0 + bfw + gap) - left_t)
    img.alpha_composite(lay_t.transform((W, H), Image.AFFINE, (1, 0, -shift, 0, 1, 0)))
    return img


def opt_c():
    """宋体细字，上下短线夹住，最克制"""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(F_SONG, 82, index=1)
    lay, tw, left = render_text("游戏已就绪", font, 20, GOLD, outline=(36, 18, 10, 160))
    img.alpha_composite(lay)
    x0, x1 = left - 12, left + tw + 12
    hair(d, x0, x1, H/2-56, LINE)
    hair(d, x0, x1, H/2+56, LINE)
    return img


for n, f in [("A", opt_a), ("B", opt_b), ("C", opt_c)]:
    im = f()
    im.save(os.path.join(OUT, "opt_%s@2x.png" % n))
    im.resize((434, 145), Image.LANCZOS).save(os.path.join(OUT, "opt_%s.png" % n))

# 三版对比：暗红底
CW, CH = 1080, 800
cmp = Image.new("RGB", (CW, CH))
cd = ImageDraw.Draw(cmp)
for y in range(CH):
    t = y/CH
    cd.line([(0, y), (CW, y)], fill=(int(62-28*t), int(14-6*t), int(20-8*t)))
y = 90
for n in ["A", "B", "C"]:
    art = Image.open(os.path.join(OUT, "opt_%s@2x.png" % n))
    cmp.paste(art, ((CW-W)//2, y), art)
    y += 240
cmp.save(os.path.join(OUT, "00-三版对比.png"))
print("ok")
