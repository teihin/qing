# -*- coding: utf-8 -*-
"""「我的」界面重设计渲染效果图：
- 当前俱乐部卡片只保留非按钮信息（高度收紧）
- 卡片内所有功能按钮迁入下方常用功能网格，统一香槟金色系，图标风格与常用功能一致
- 输出 750x1624 首屏效果图（1500x3248）与完整滚动全览长图
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = "/Volumes/SSD/qing"
EP = ROOT + "/design-previews/效果图V10-new/04-我的"
SRC = ROOT + "/design-previews/效果图V10-new/_source/04-我的"
OLD = EP + "/01-我的.png"
BG = ROOT + "/assets/V10/04-我的/my_screen_bg.png"
CARD = ROOT + "/assets/V10/04-我的/my_club_card.png"
FN_DIR = ROOT + "/assets/V10/04-我的"
FONT = ROOT + "/assets/font/PingFF.ttf"
sys.path.insert(0, SRC)
import gen_club_fn_icons as clubicons

W, H = 1500, 3248
L = 2  # design 750x1624 -> 1500x3248

C_GOLD_HI = (246, 222, 170)
C_GOLD_LO = (190, 143, 78)
C_TEXT = (246, 236, 216)
C_MUTED = (196, 170, 132)
C_CHAMP = (235, 204, 148)

def font(sz, bold=False):
    return ImageFont.truetype(FONT, sz)

def text_w(d, txt, f):
    return d.textlength(txt, font=f)

def plain(d, xy, txt, sz, color, anchor="la", shadow=True, stroke=0, bold=False, tracking=0):
    f = font(sz)
    if tracking:
        x, y = xy
        if anchor[0] == "m":
            total = sum(text_w(d, ch, f) for ch in txt) + tracking * (len(txt) - 1)
            x -= total / 2
        elif anchor[0] == "r":
            total = sum(text_w(d, ch, f) for ch in txt) + tracking * (len(txt) - 1)
            x -= total
        for ch in txt:
            if shadow:
                d.text((x + 2, y + 3), ch, font=f, fill=(0, 0, 0, 150), anchor="l" + anchor[1])
            d.text((x, y), ch, font=f, fill=color, anchor="l" + anchor[1], stroke_width=stroke, stroke_fill=(22, 13, 10, 220))
            x += text_w(d, ch, f) + tracking
        return
    if shadow:
        d.text((xy[0] + 2, xy[1] + 3), txt, font=f, fill=(0, 0, 0, 160), anchor=anchor)
    d.text(xy, txt, font=f, fill=color, anchor=anchor, stroke_width=stroke, stroke_fill=(22, 13, 10, 220))

def gradient_text(txt, sz, hi, mid, lo, tracking=0, stroke=(40, 20, 10, 230)):
    f = font(sz)
    tmp = Image.new("L", (10, 10)); d = ImageDraw.Draw(tmp)
    widths = [d.textlength(ch, font=f) for ch in txt]
    tw = int(sum(widths) + tracking * (len(txt) - 1)) + sz * 2
    asc, desc = f.getmetrics()
    im = Image.new("L", (tw, asc + desc + 12), 0)
    dd = ImageDraw.Draw(im)
    x = sz
    for ch, cw in zip(txt, widths):
        dd.text((x, 4), ch, font=f, fill=255)
        x += cw + tracking
    bb = im.getbbox(); im = im.crop(bb)
    w, h = im.size
    g = np.linspace(0, 1, h).reshape(h, 1)
    rgba = np.zeros((h, w, 4))
    for i in range(3):
        rgba[:, :, i] = np.array(hi[i]) * (1 - g) + np.array(lo[i]) * g
    rgba[:, :, 3] = np.array(im)
    body = Image.fromarray(rgba.astype(np.uint8), "RGBA")
    m = im.filter(ImageFilter.MaxFilter(3))
    st = Image.new("RGBA", (w, h), stroke); st.putalpha(m.point(lambda v: int(v * 0.8)))
    out = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    out.alpha_composite(st, (4, 4)); out.alpha_composite(body, (4, 4))
    return out

def mixed_right(d, right_x, cy, segs, sz, anchor="rm"):
    f = font(sz)
    total = sum(text_w(d, s, f) for s, _ in segs)
    x = right_x - total
    for s, col in segs:
        d.text((x + 1, cy + 2), s, font=f, fill=(0, 0, 0, 150), anchor="lm")
        d.text((x, cy), s, font=f, fill=col, anchor="lm")
        x += text_w(d, s, f)

def nine_slice_vertical(src, out_h, top=150, bottom=150):
    w, h = src.size
    out = Image.new("RGBA", (w, out_h), (0, 0, 0, 0))
    out.alpha_composite(src.crop((0, 0, w, top)), (0, 0))
    mid = src.crop((0, top, w, h - bottom)).resize((w, out_h - top - bottom), Image.LANCZOS)
    out.alpha_composite(mid, (0, top))
    out.alpha_composite(src.crop((0, h - bottom, w, h)), (0, out_h - bottom))
    return out

def rounded_mask(size, radius, ss=4):
    w, h = size
    m = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius=radius * ss, fill=255)
    return m.resize((w, h), Image.LANCZOS)

def radial_mask(size, ss=4):
    w, h = size
    m = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(m)
    d.ellipse((0, 0, w * ss - 1, h * ss - 1), fill=255)
    return m.resize((w, h), Image.LANCZOS)

def make_background(full_h):
    bg = Image.open(BG).convert("RGB").resize((W, 3248), Image.LANCZOS)
    if full_h > 3248:
        # 向下延展时轻微压暗并重复底部暗区
        canvas = Image.new("RGB", (W, full_h), (10, 8, 9))
        canvas.paste(bg, (0, 0))
        tail = bg.crop((0, 3248 - 600, W, 3248)).resize((W, full_h - 3248 + 20), Image.LANCZOS)
        canvas.paste(tail, (0, 3248 - 20))
        bg = canvas
    # 压暗中间内容区，保证黑金卡片/图标高级通透
    arr = np.array(bg, np.float32)
    yy = np.linspace(0, 1, full_h)
    top_fade = np.clip((yy * full_h - 520) / 260.0, 0, 1)
    overlay = np.zeros((full_h, W, 4), np.uint8)
    overlay[..., 3] = (top_fade[:, None] * 178).astype(np.uint8)
    ov = Image.fromarray(overlay, "RGBA")
    bg = Image.alpha_composite(bg.convert("RGBA"), ov).convert("RGB")
    return bg

def build_page(full=False):
    page_h = 3320 if full else 3248
    base = make_background(page_h).convert("RGBA")

    # 顶部资料卡：直接复用已验收的 01-我的.png 资料卡区域（含头像/数据）
    old = Image.open(OLD).convert("RGBA")
    prof_mask = Image.open(ROOT + "/assets/V10/04-我的/my_profile_card.png").convert("RGBA").split()[3]
    prof = old.crop((60, 60, 1440, 612))
    base.paste(prof, (60, 60), prof_mask)

    # ===== 紧凑版当前俱乐部卡片（只留非按钮信息） =====
    card_x, card_y, card_w, card_h = 60, 622, 1380, 430
    card_src = Image.open(CARD).convert("RGBA")
    card_img = nine_slice_vertical(card_src, card_h, 150, 150)
    # 外发光/阴影
    shadow = Image.new("RGBA", (card_w + 80, card_h + 80), (0, 0, 0, 0))
    shd = ImageDraw.Draw(shadow)
    shd.rounded_rectangle((40, 44, card_w + 40, card_h + 44), radius=46, fill=(0, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    base.alpha_composite(shadow, (card_x - 40, card_y - 30))
    glow = Image.new("RGBA", (card_w + 80, card_h + 80), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.rounded_rectangle((40, 40, card_w + 40, card_h + 40), radius=44, outline=(190, 76, 52, 80), width=3)
    glow = glow.filter(ImageFilter.GaussianBlur(10))
    base.alpha_composite(glow, (card_x - 40, card_y - 40))
    base.alpha_composite(card_img, (card_x, card_y))

    d = ImageDraw.Draw(base)
    # 栏目
    d.polygon([(card_x + 68, card_y + 54), (card_x + 78, card_y + 44), (card_x + 88, card_y + 54), (card_x + 78, card_y + 64)], fill=(188, 146, 92, 255))
    plain(d, (card_x + 102, card_y + 54), "当前俱乐部", 40, (198, 165, 118), anchor="lm", shadow=False)

    # 俱乐部徽记（从原图按圆形抠出复用）
    crest = old.crop((106, 700, 264, 858))
    crest = crest.resize((156, 156), Image.LANCZOS)
    crest.putalpha(radial_mask((156, 156)))
    base.alpha_composite(crest, (card_x + 46, card_y + 82))

    # 俱乐部名
    d.text((card_x + 244, card_y + 121), "星海俱乐部", font=font(80), fill=(0, 0, 0, 170), anchor="lm")
    d.text((card_x + 242, card_y + 118), "星海俱乐部", font=font(80), fill=(248, 241, 229), anchor="lm", stroke_width=1, stroke_fill=(248, 241, 229))
    # 身份牌（复用原图金底大盟主）
    badge = old.crop((1205, 675, 1401, 738))
    badge.putalpha(rounded_mask(badge.size, 28))
    base.alpha_composite(badge, (card_x + card_w - 48 - badge.width, card_y + 40))

    # 邀请码
    plain(d, (card_x + 244, card_y + 208), "邀请码", 46, (188, 164, 132), anchor="lm", shadow=False)
    x_inv = card_x + 244 + text_w(d, "邀请码", font(46)) + 32
    d.text((x_inv + 1, card_y + 210), "115967", font=font(52), fill=(0, 0, 0, 160), anchor="lm")
    d.text((x_inv, card_y + 208), "115967", font=font(52), fill=(241, 208, 152), anchor="lm")
    # 复制图标
    ix = x_inv + text_w(d, "115967", font(52)) + 32
    iy = card_y + 208
    d.rounded_rectangle((ix, iy - 15, ix + 23, iy + 14), radius=4, outline=(195, 160, 108, 255), width=3)
    d.rounded_rectangle((ix - 8, iy - 21, ix + 15, iy + 8), radius=4, outline=(195, 160, 108, 255), width=3)

    # 右侧：额度 / 钻石池
    mixed_right(d, card_x + card_w - 56, card_y + 150, [("额度 ", (203, 180, 148)), ("0", (247, 231, 203)), (" 元", (203, 180, 148))], 44)
    mixed_right(d, card_x + card_w - 56, card_y + 206, [("钻石池 ", (203, 180, 148)), ("0", (126, 199, 246))], 44)

    # 分隔线
    line = Image.new("RGBA", (card_w - 112, 2), (0, 0, 0, 0))
    la = np.zeros((2, card_w - 112, 4), np.uint8)
    xs = np.linspace(-1, 1, card_w - 112)
    a = (np.clip(1 - np.abs(xs), 0, 1) ** 0.7 * 105).astype(np.uint8)
    la[..., 0] = 201; la[..., 1] = 165; la[..., 2] = 108; la[..., 3] = a[None, :]
    base.alpha_composite(Image.fromarray(la, "RGBA"), (card_x + 56, card_y + 278))
    d = ImageDraw.Draw(base)

    # 联盟行
    ay = card_y + 344
    d.polygon([(card_x + 66, ay), (card_x + 75, ay - 9), (card_x + 84, ay), (card_x + 75, ay + 9)], fill=(183, 143, 92, 255))
    plain(d, (card_x + 98, ay), "观潮汐 (774134)", 44, (222, 200, 168), anchor="lm", shadow=True)
    mixed_right(d, card_x + card_w - 56, ay, [("联盟池 ", (203, 180, 148)), ("367,539 元", (244, 218, 173))], 46)

    # ===== 常用功能标题 =====
    title_y = 1140
    gt = gradient_text("常用功能", 62, (255, 242, 210), (238, 207, 150), (188, 142, 82), tracking=4)
    base.alpha_composite(gt, (W // 2 - gt.width // 2, title_y - gt.height // 2))
    d = ImageDraw.Draw(base)
    for side in (-1, 1):
        if side < 0:
            x0, x1 = 330, 560
        else:
            x0, x1 = 940, 1170
        for x in range(x0, x1):
            t = (x - x0) / (x1 - x0)
            if side > 0: t = 1 - t
            a = int(110 * (t ** 1.4))
            d.point((x, title_y), fill=(213, 174, 112, a))
            d.point((x, title_y + 1), fill=(213, 174, 112, int(a * .55)))
        dx = 566 if side < 0 else 934
        d.polygon([(dx - 7, title_y), (dx, title_y - 7), (dx + 7, title_y), (dx, title_y + 7)], fill=(226, 190, 132, 230))

    # ===== 常用功能网格：迁入的俱乐部按钮排最前（同色系），原有功能顺序不变 =====
    club_paths = clubicons.build("/tmp/club_fn_render")
    club_list = [(lb, p) for _, lb, p in club_paths]
    old_list = [
        ("上下记录", "my_fn_01.png"), ("钻石池消耗", "my_fn_02.png"), ("赠送金币", "my_fn_03.png"), ("金币流向", "my_fn_04.png"),
        ("兑换钻石", "my_fn_05.png"), ("钻石流向", "my_fn_06.png"), ("我的战绩", "my_fn_07.png"), ("系统设置", "my_fn_08.png"),
        ("额度授权记录", "my_fn_09.png"), ("逃跑惩罚统计", "my_fn_10.png"), ("代理", "my_fn_11.png"), ("推广二维码", "my_fn_12.png"),
    ]
    items = [(lb, p, True) for lb, p in club_list] + [(lb, FN_DIR + "/" + fn, False) for lb, fn in old_list]
    grid_top = 1196
    row_pitch = 410
    col_x = [111 * L, 287 * L, 463 * L, 639 * L]
    label_cy_off = 296
    for i, (lb, p, is_club) in enumerate(items):
        r, c = divmod(i, 4)
        cx = col_x[c]
        top = grid_top + r * row_pitch
        ic = Image.open(p).convert("RGBA").resize((248, 248), Image.LANCZOS)
        base.alpha_composite(ic, (cx - 124, top))
        # label 字号自适应，统一奶油白；迁入项用香槟金偏白以示同色系
        sz = 48
        f = font(sz)
        tmpd = ImageDraw.Draw(base)
        while text_w(tmpd, lb, f) > 308 and sz > 38:
            sz -= 2; f = font(sz)
        col = (250, 232, 202) if is_club else (245, 236, 220)
        # 描边阴影
        base_d = ImageDraw.Draw(base)
        base_d.text((cx + 1, top + label_cy_off + 2), lb, font=f, fill=(0, 0, 0, 190), anchor="mm")
        base_d.text((cx, top + label_cy_off), lb, font=f, fill=col, anchor="mm", stroke_width=1, stroke_fill=(20, 12, 9, 210))

    # 首屏：底部导航条复用原效果图；上方做轻微暗角过渡
    if not full:
        d = ImageDraw.Draw(base)
        for y in range(2760, 2940):
            t = (y - 2760) / 180.0
            d.line((0, y, W, y), fill=(9, 7, 8, int(160 * t * t)))
        nav = old.crop((0, 2926, 1500, 3248))
        base.alpha_composite(nav, (0, 2926))

    # 页脚
    fy = (3242 if full else 2884)
    plain(ImageDraw.Draw(base), (W // 2, fy), "NG POKER · PRIVATE CLUB", 27, (168, 134, 90), anchor="mm", shadow=False, tracking=7)

    return base.convert("RGB")

def main():
    os.makedirs(EP, exist_ok=True)
    p1 = EP + "/07-我的-俱乐部按钮迁入常用功能-效果图.png"
    p2 = EP + "/08-我的-常用功能全览.png"
    im1 = build_page(full=False); im1.save(p1)
    im2 = build_page(full=True); im2.save(p2)
    # 小尺寸缩略预览便于检查
    im1.resize((750, 1624), Image.LANCZOS).save("/tmp/my_redesign_preview.png")
    im2.resize((750, 1660), Image.LANCZOS).save("/tmp/my_redesign_full_preview.png")
    print("saved", p1, im1.size, p2, im2.size)

if __name__ == "__main__":
    main()
