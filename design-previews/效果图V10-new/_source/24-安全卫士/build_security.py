# -*- coding: utf-8 -*-
"""V10 安全卫士：盾牌图标 + 安全卫士/封禁名单弹窗效果图（750×1624）。"""
import os, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = "/Volumes/SSD/qing"
OUT = os.path.join(ROOT, "design-previews/效果图V10-new/24-安全卫士")
BG_SRC = "/Users/yy/Library/Application Support/Doubao/ClipboardTemp/d2cd8348-de3f-4885-9c56-fcf83b360de0.png"
K = 2
W, H = 750, 1624
F_W3 = ("/System/Library/Fonts/Hiragino Sans GB.ttc", 1)
F_W6 = ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2)
F_SONG = ("/System/Library/Fonts/Supplemental/Songti.ttc", 1)

GOLD_STOPS = [(255, 240, 207), (232, 202, 150), (176, 134, 78)]
DIAMOND = lambda cx, cy, r, c: [(cx, cy-r), (cx+r, cy), (cx, cy+r), (cx-r, cy)]


def font(spec, size):
    return ImageFont.truetype(spec[0], int(round(size*K)), index=spec[1])


def vgrad_img(w, h, stops):
    im = Image.new("RGB", (1, h))
    px = im.load()
    for y in range(h):
        t = y/(h-1) if h > 1 else 0
        if len(stops) == 2:
            a, b, u = stops[0], stops[1], t
        else:
            if t < 0.5:
                a, b, u = stops[0], stops[1], t/0.5
            else:
                a, b, u = stops[1], stops[2], (t-0.5)/0.5
        px[0, y] = tuple(int(a[i]+(b[i]-a[i])*u) for i in range(3))
    return im.resize((w, h), Image.BILINEAR).convert("RGBA")


def cubic(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n+1):
        t = i/n
        mt = 1-t
        x = mt**3*p0[0] + 3*mt*mt*t*p1[0] + 3*mt*t*t*p2[0] + t**3*p3[0]
        y = mt**3*p0[1] + 3*mt*mt*t*p1[1] + 3*mt*t*t*p2[1] + t**3*p3[1]
        out.append((x, y))
    return out


def shield_pts(cx, cy, w, h, sx=1.0, sy=1.0, dy=0.0):
    hw, hh = w/2*sx, h/2*sy
    left, right = cx-hw, cx+hw
    top, bot = cy-hh+dy, cy+hh+dy
    pts = []
    pts += cubic((cx, top), (cx+hw*0.45, top+hh*0.02), (right, top+hh*0.16), (right, top+hh*0.30), 16)
    pts += [(right, cy-hh*0.10+dy)]
    pts += cubic((right, cy-hh*0.10+dy), (right, cy+hh*0.30+dy), (cx+hw*0.62, cy+hh*0.68+dy), (cx, bot), 24)
    pts += cubic((cx, bot), (cx-hw*0.62, cy+hh*0.68+dy), (left, cy+hh*0.30+dy), (left, cy-hh*0.10+dy), 24)
    pts += [(left, top+hh*0.30)] if False else []
    # mirror top
    pts += cubic((left, cy-hh*0.10+dy), (left, top+hh*0.30+dy), (left, top+hh*0.30+dy), (left, top+hh*0.30), 1)
    pts += cubic((left, top+hh*0.30), (left, top+hh*0.16), (cx-hw*0.45, top+hh*0.02), (cx, top), 16)
    return pts


def shield_art(w, h, outline_only=False, check=True, glow=True):
    """绘制盾牌图标，返回 (w*K, h*K) RGBA。"""
    pad = int(18*K)
    TW, TH = int(w*K)+pad*2, int(h*K)+pad*2
    SS = 2
    cw, ch = TW*SS, TH*SS
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    cx, cy = cw/2, ch/2
    sw, sh = w*K*SS, h*K*SS

    # 外发光
    if glow:
        gl = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        gp = shield_pts(cx, cy, sw*1.02, sh*1.02)
        gd.polygon(gp, fill=(190, 32, 38, 110))
        gl = gl.filter(ImageFilter.GaussianBlur(9*K*SS/2))
        img.alpha_composite(gl)
        gl2 = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        ImageDraw.Draw(gl2).polygon(shield_pts(cx, cy, sw*0.99, sh*0.99), fill=(240, 198, 124, 45))
        gl2 = gl2.filter(ImageFilter.GaussianBlur(3*K*SS/2))
        img.alpha_composite(gl2)

    # 金色外框
    outer = shield_pts(cx, cy, sw, sh)
    m = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(m).polygon(outer, fill=255)
    g_outer = vgrad_img(cw, ch, [(255, 239, 205), (223, 185, 125), (150, 106, 56)])
    g_outer.putalpha(m)
    img.alpha_composite(g_outer)

    # 内层玻璃盾身
    inner = shield_pts(cx, cy, sw*0.84, sh*0.86, dy=sh*0.005)
    imask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(imask).polygon(inner, fill=255)
    body = vgrad_img(cw, ch, [(78, 20, 26), (42, 10, 15), (20, 6, 9)])
    body.putalpha(imask)
    img.alpha_composite(body)
    # 内部红光
    rad = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rad)
    rd.ellipse((cx-sw*0.34, cy-sh*0.34, cx+sw*0.34, cy+sh*0.20), fill=(205, 49, 49, 95))
    rad = rad.filter(ImageFilter.GaussianBlur(10*K*SS/2))
    rad.putalpha(Image.composite(rad.getchannel("A"), Image.new("L", (cw, ch), 0), imask))
    img.alpha_composite(rad)
    # 内细金边
    il = ImageDraw.Draw(img)
    il.line(inner+[inner[0]], fill=(238, 207, 152, 150), width=max(1, int(1.1*K*SS)), joint="curve")

    if check:
        # 对勾
        ck = Image.new("L", (cw, ch), 0)
        cd = ImageDraw.Draw(ck)
        p1 = (cx-sw*0.20, cy+sh*0.015)
        p2 = (cx-sw*0.04, cy+sh*0.16)
        p3 = (cx+sw*0.24, cy-sh*0.13)
        lw = int(sw*0.095)
        cd.line([p1, p2, p3], fill=255, width=lw, joint="curve")
        r = lw//2
        for p in (p1, p2, p3):
            cd.ellipse((p[0]-r, p[1]-r, p[0]+r, p[1]+r), fill=255)
        ck = ck.filter(ImageFilter.GaussianBlur(0.5*SS))
        gck = vgrad_img(cw, ch, [(255, 244, 216), (231, 198, 140), (168, 126, 72)])
        gck.putalpha(ck)
        # 轻微阴影
        shd = ck.filter(ImageFilter.GaussianBlur(2*K*SS/2))
        sl = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        sl.putalpha(shd.point(lambda v: int(v*0.55)))
        img.alpha_composite(sl)
        img.alpha_composite(gck)

    out = img.resize((TW, TH), Image.LANCZOS)
    if not glow:
        return out
    return out


def paste_shield(canvas, cx, cy, w, h, check=True, glow=True):
    art = shield_art(w, h, check=check, glow=glow)
    canvas.alpha_composite(art, (int(cx*K - art.width/2), int(cy*K - art.height/2)))


def rrect(draw, box, r, fill=None, outline=None, width=1):
    x0, y0, x1, y1 = [v*K for v in box]
    draw.rounded_rectangle([x0, y0, x1, y1], radius=r*K, fill=fill, outline=outline, width=max(1, int(round(width*K))))


def main_canvas():
    bg = Image.open(BG_SRC).convert("RGB").crop((11, 13, 761, 1637)).resize((W*K, H*K), Image.LANCZOS).convert("RGBA")
    dark = Image.new("RGBA", bg.size, (6, 2, 4, 150))
    bg.alpha_composite(dark)
    return bg


def text_gold(canvas, text, x, y, size, spec=F_W6, tracking=0, stops=GOLD_STOPS, align="left", anchor="la", outline=(28, 12, 8, 150)):
    """x,y 为逻辑左上/中心（由 align 控制左/中），anchor='la' 表示 y 为字体顶部。返回逻辑宽度。"""
    f = font(spec, size)
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    adv = [tmp.textlength(c, font=f) for c in text]
    total = sum(adv) + tracking*K*(len(text)-1)
    if align == "center":
        x = x - (total/K)/2
    elif align == "right":
        x = x - total/K
    px, py = int(x*K), int(y*K)
    mask = Image.new("L", canvas.size, 0)
    md = ImageDraw.Draw(mask)
    cur = px
    for c, a in zip(text, adv):
        md.text((cur, py), c, font=f, fill=255, anchor="la")
        cur += a + tracking*K
    if outline:
        om = mask.filter(ImageFilter.MaxFilter(5))
        oc = Image.new("RGBA", canvas.size, outline)
        oc.putalpha(om.point(lambda v: int(v*outline[3]/255)))
        canvas.alpha_composite(oc)
    g = vgrad_img(canvas.size[0], canvas.size[1], stops)
    g.putalpha(mask)
    canvas.alpha_composite(g)
    bbox = mask.getbbox()
    return total/K, (bbox[1]/K if bbox else y), ((bbox[3]-bbox[1])/K if bbox else size)


def text_plain(canvas, text, x, y, size, spec=F_W3, color=(232, 218, 200, 255), align="left", anchor="la", tracking=0):
    f = font(spec, size)
    d = ImageDraw.Draw(canvas)
    if align == "center":
        anchor = "ma"
    elif align == "right":
        anchor = "ra"
    if tracking:
        tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        adv = [tmp.textlength(c, font=f) for c in text]
        total = sum(adv) + tracking*K*(len(text)-1)
        cur = x*K - (total/2 if align == "center" else (total if align == "right" else 0))
        for c, a in zip(text, adv):
            d.text((cur, y*K), c, font=f, fill=color, anchor="la")
            cur += a + tracking*K
    else:
        d.text((x*K, y*K), text, font=f, fill=color, anchor=anchor)


def draw_glow_rrect(canvas, box, r, color, blur=18, alpha=140, grow=0):
    lay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x0, y0, x1, y1 = [(v-grow)*K for v in box]
    d.rounded_rectangle([x0, y0, x1, y1], radius=(r+grow)*K, fill=color+(alpha,))
    lay = lay.filter(ImageFilter.GaussianBlur(blur*K/2))
    canvas.alpha_composite(lay)


def draw_panel(canvas):
    box = (63, 384, 687, 1114)
    # 外层阴影/红光
    draw_glow_rrect(canvas, box, 26, (120, 16, 24), blur=36, alpha=110, grow=4)
    lay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x0, y0, x1, y1 = [v*K for v in box]
    d.rounded_rectangle([x0, y0, x1, y1], radius=26*K)
    canvas.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0)))  # placeholder
    # 面板底
    m = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([x0, y0, x1, y1], radius=26*K, fill=255)
    grad = vgrad_img(canvas.size[0], canvas.size[1], [(36, 13, 18), (22, 8, 12), (11, 5, 8)])
    grad.putalpha(m.point(lambda v: int(v*0.985)))
    canvas.alpha_composite(grad)
    # 顶部红霓虹细线与柔光
    draw_glow_rrect(canvas, (150, 383, 600, 389), 3, (214, 38, 46), blur=14, alpha=95)
    neon = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    nd = ImageDraw.Draw(neon)
    nd.line([(170*K, 386*K), (580*K, 386*K)], fill=(238, 92, 86, 150), width=max(1, int(1.4*K)))
    nm = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(nm).line([(150*K, 386*K), (600*K, 386*K)], fill=255, width=max(1, int(2.2*K)))
    neon.putalpha(Image.composite(neon.getchannel("A"), Image.new("L", canvas.size, 0), nm))
    canvas.alpha_composite(neon)
    d = ImageDraw.Draw(canvas)
    # 外金边、内红线
    d.rounded_rectangle([x0, y0, x1, y1], radius=26*K, outline=(214, 176, 118, 170), width=max(1, int(1.6*K)))
    d.rounded_rectangle([x0+5*K, y0+5*K, x1-5*K, y1-5*K], radius=22*K, outline=(198, 48, 54, 95), width=max(1, int(1.0*K)))
    # 四角金角标
    L = 18*K
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        px = x0+10*K if sx > 0 else x1-10*K
        py = y0+10*K if sy > 0 else y1-10*K
        d.line([(px, py), (px+sx*L, py)], fill=(240, 209, 154, 210), width=max(1, int(1.4*K)))
        d.line([(px, py), (px, py+sy*L)], fill=(240, 209, 154, 210), width=max(1, int(1.4*K)))


def draw_tabs(canvas, active):
    box = (87, 412, 655, 494)
    rrect(ImageDraw.Draw(canvas), box, 14, fill=(15, 7, 10, 235), outline=(74, 38, 41, 210), width=1.1)
    half = (box[2]-box[0])/2
    labels = ["安全卫士", "封禁名单"]
    for i, lab in enumerate(labels):
        bx0 = box[0]+6 + i*half + (2 if i == 0 else 0)
        bx1 = box[0]+6 + (i+1)*half - (2 if i == 1 else 0)
        b = (bx0, box[1]+6, bx1, box[3]-6)
        if i == active:
            draw_glow_rrect(canvas, b, 11, (160, 34, 38), blur=12, alpha=60)
            m = Image.new("L", canvas.size, 0)
            ImageDraw.Draw(m).rounded_rectangle([v*K for v in b], radius=11*K, fill=255)
            g = vgrad_img(canvas.size[0], canvas.size[1], [(76, 24, 28), (42, 13, 17)])
            g.putalpha(m)
            canvas.alpha_composite(g)
            rrect(ImageDraw.Draw(canvas), b, 11, outline=(222, 184, 126, 205), width=1.2)
            text_gold(canvas, lab, (b[0]+b[2])/2, b[1]+(b[3]-b[1])/2-17, 27, F_W6, tracking=1, align="center")
        else:
            text_plain(canvas, lab, (b[0]+b[2])/2, b[1]+(b[3]-b[1])/2-17, 27, F_W3, color=(170, 143, 130, 255), align="center")
    # 关闭按钮
    ccx, ccy, cr = 657, 400, 24
    d = ImageDraw.Draw(canvas)
    d.ellipse([(ccx-cr)*K, (ccy-cr)*K, (ccx+cr)*K, (ccy+cr)*K], fill=(28, 11, 14, 255), outline=(214, 174, 116, 205), width=max(1, int(1.4*K)))
    for a, b in (((-1, -1), (1, 1)), ((-1, 1), (1, -1))):
        d.line([((ccx+a[0]*8)*K, (ccy+a[1]*8)*K), ((ccx+b[0]*8)*K, (ccy+b[1]*8)*K)], fill=(244, 214, 162, 255), width=max(1, int(2.2*K)))


def draw_feature_card(canvas, box, text):
    rrect(ImageDraw.Draw(canvas), box, 14, fill=(24, 10, 14, 228), outline=(114, 74, 66, 95), width=1)
    # 顶部高光细线
    d = ImageDraw.Draw(canvas)
    d.line([((box[0]+18)*K, (box[1]+1.5)*K), ((box[2]-18)*K, (box[1]+1.5)*K)], fill=(238, 205, 150, 35), width=max(1, int(1*K)))
    cy = (box[1]+box[3])/2
    paste_shield(canvas, box[0]+54, cy+1, 34, 38, glow=False)
    text_plain(canvas, text, box[0]+86, cy-16, 25, F_W6, color=(235, 222, 202, 255))


def draw_stat_card(canvas, box, label, value):
    rrect(ImageDraw.Draw(canvas), box, 14, fill=(20, 8, 12, 230), outline=(126, 84, 74, 100), width=1)
    text_plain(canvas, label, (box[0]+box[2])/2, box[1]+22, 21, F_W3, color=(190, 164, 142, 255), align="center")
    text_gold(canvas, value, (box[0]+box[2])/2, box[1]+56, 52, F_W6, align="center", stops=[(255, 233, 193), (238, 190, 130), (226, 118, 86)])


def build_main_tab():
    c = main_canvas()
    draw_panel(c)
    draw_tabs(c, 0)
    # 标题与副标题
    text_gold(c, "NG·卫士", 100, 521, 58, F_W6, tracking=1)
    # 副标题前小盾
    paste_shield(c, 113, 604, 20, 23, glow=False)
    text_plain(c, "7×24 小时全方位实时防护", 132, 591, 23, F_W3, color=(216, 190, 155, 255))
    # 主盾牌
    paste_shield(c, 536, 610, 176, 190)
    # 功能四格
    gw, gap = 273, 14
    x0, y0, ch, vgap = 95, 722, 92, 12
    items = ["作弊工具检测", "伙牌检测", "禁止数据采集", "禁用模拟器"]
    for i, t in enumerate(items):
        r, col = divmod(i, 2)
        bx = x0 + col*(gw+gap)
        by = y0 + r*(ch+vgap)
        draw_feature_card(c, (bx, by, bx+gw, by+ch), t)
    # 统计卡
    sy0, sh = 942, 132
    draw_stat_card(c, (95, sy0, 369, sy0+sh), "近 30 天封禁人数", "128")
    draw_stat_card(c, (381, sy0, 655, sy0+sh), "近 3 天封禁人数", "12")
    c.resize((W, H), Image.LANCZOS).save(os.path.join(OUT, "01-安全卫士-弹窗效果.png"))


def draw_user_icon(canvas, cx, cy, r):
    d = ImageDraw.Draw(canvas)
    d.ellipse([(cx-r)*K, (cy-r)*K, (cx+r)*K, (cy+r)*K], fill=(38, 17, 21, 255), outline=(184, 148, 98, 110), width=max(1, int(1*K)))
    # 简化半身
    d.ellipse([(cx-r*0.26)*K, (cy-r*0.48)*K, (cx+r*0.26)*K, (cy+r*0.04)*K], fill=(126, 102, 86, 255))
    d.pieslice([(cx-r*0.55)*K, (cy+r*0.02)*K, (cx+r*0.55)*K, (cy+r*1.05)*K], 180, 360, fill=(126, 102, 86, 255))


def build_list_tab():
    c = main_canvas()
    draw_panel(c)
    draw_tabs(c, 1)
    text_gold(c, "封禁名单", 100, 526, 38, F_W6, tracking=1)
    text_plain(c, "违规账号将视情节封禁 3 天或 30 天", 100, 582, 20, F_W3, color=(166, 141, 126, 255))
    # 右侧小标
    d = ImageDraw.Draw(c)
    d.ellipse([(548-3)*K, (545-3)*K, (548+3)*K, (545+3)*K], fill=(222, 74, 74, 255))
    text_plain(c, "名单实时更新", 558, 534, 18, F_W3, color=(174, 148, 132, 255))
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
        box = (x0, y, x1, y+rh)
        rrect(d, box, 13, fill=(24, 10, 14, 232), outline=(106, 68, 62, 90), width=1)
        cy = y+rh/2
        draw_user_icon(c, x0+42, cy, 24)
        text_plain(c, name, x0+78, cy-21, 22, F_W6, color=(234, 219, 198, 255))
        text_plain(c, uid, x0+78, cy+4, 16, F_W3, color=(143, 122, 112, 255))
        # 原因胶囊
        rw = 148
        rx0 = x0+230
        rb = (rx0, cy-17, rx0+rw, cy+17)
        rrect(d, rb, 17, fill=(60, 19, 24, 255), outline=(196, 76, 76, 210), width=1)
        text_plain(c, reason, rx0+rw/2, cy-12, 18, F_W3, color=(243, 190, 176, 255), align="center")
        text_plain(c, dur, x1-22, cy-14, 21, F_W6, color=(231, 198, 144, 255), align="right")
        y += rh+gap
    c.resize((W, H), Image.LANCZOS).save(os.path.join(OUT, "02-封禁名单-弹窗效果.png"))


def build_icon_board():
    BW, BH = 900, 560
    K2 = 2
    img = Image.new("RGBA", (BW*K2, BH*K2), (0, 0, 0, 0))
    # 背景暗红渐变
    bg = vgrad_img(BW*K2, BH*K2, [(48, 13, 19), (24, 7, 11)])
    img.alpha_composite(bg)
    # 细红/金框
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([12*K2, 12*K2, (BW-12)*K2, (BH-12)*K2], radius=18*K2, outline=(196, 156, 104, 110), width=2*K2)
    d.rounded_rectangle([18*K2, 18*K2, (BW-18)*K2, (BH-18)*K2], radius=14*K2, outline=(184, 46, 52, 75), width=1*K2)
    # 左侧大盾
    art = shield_art(190, 208)
    art_s = art.resize((int(art.width*K2/K), int(art.height*K2/K)), Image.LANCZOS)
    img.alpha_composite(art_s, (int(210*K2-art_s.width/2), int(250*K2-art_s.height/2)))
    # 标题（用主画布字体会按 K=2 绘制，这里 K2 相同）
    tmpc = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d2 = ImageDraw.Draw(img)
    f = ImageFont.truetype(F_W6[0], 34*K2, index=F_W6[1])
    d2.text((372*K2, 70*K2), "安全卫士 · 盾牌图标", font=f, fill=(246, 228, 198, 255))
    f2 = ImageFont.truetype(F_W3[0], 18*K2, index=F_W3[1])
    d2.text((372*K2, 124*K2), "绯红玻璃盾身 + 香槟金细边 + 金色对勾，与 V10 黑红玻璃语言一致", font=f2, fill=(184, 160, 140, 255))
    d2.text((372*K2, 156*K2), "右下角入口建议 88×100 触控热区，可叠加轻微红金呼吸光", font=f2, fill=(184, 160, 140, 255))
    # 多尺寸
    sizes = [(112, 122, "112"), (88, 96, "88"), (64, 70, "64"), (44, 48, "44")]
    x = 400
    for sw_, sh_, lab in sizes:
        a = shield_art(sw_, sh_, glow=True)
        img.alpha_composite(a, (int((x+sw_/2)*K2 - a.width/2), int(360*K2 - a.height/2)))
        f3 = ImageFont.truetype(F_W3[0], 15*K2, index=F_W3[1])
        tw = d2.textlength(lab, font=f3)
        d2.text(((x+sw_/2)*K2 - tw/2, 466*K2), lab + " px", font=f3, fill=(190, 164, 142, 255))
        x += 128
    # 底部规格
    f4 = ImageFont.truetype(F_W3[0], 16*K2, index=F_W3[1])
    d2.text((372*K2, 508*K2), "图标形态：盾牌（非圆形底）｜主色：香槟金 / 宝石红｜静态展示", font=f4, fill=(166, 141, 126, 255))
    img.resize((BW, BH), Image.LANCZOS).save(os.path.join(OUT, "03-盾牌图标-规格.png"))


def draw_shield_on_table():
    # 实机落位：真实牌桌截图 + 右下角盾牌（麦克风上方）
    bg = Image.open(BG_SRC).convert("RGB").crop((11, 13, 761, 1637)).resize((W*K, H*K), Image.LANCZOS).convert("RGBA")
    # 轻微压暗但不影响观感（维持原图）
    paste_shield(bg, 700, 1428, 76, 86)
    bg.resize((W, H), Image.LANCZOS).save(os.path.join(OUT, "04-实机落位-右下角盾牌.png"))


def save_icon_png():
    art = shield_art(128, 140)
    # 裁掉对称留白到 256x280? 保留透明边距
    art.save(os.path.join(OUT, "05-盾牌图标-透明底@2x.png"))


if __name__ == "__main__":
    build_main_tab()
    build_list_tab()
    build_icon_board()
    draw_shield_on_table()
    save_icon_png()
    print("done")
