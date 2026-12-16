# -*- coding: utf-8 -*-
"""生成「对话聊天」V10 素版切图到 assets/V10/06-消息/chat/，并写 meta 与 /tmp/chat_ids.json。"""
import json
import math
import os
import uuid
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = '/Volumes/SSD/qing'
OUTDIR = ROOT + '/assets/V10/06-消息/chat'
FONT = ROOT + '/assets/font/PingFF.ttf'
F_LATIN_BLACK = '/System/Library/Fonts/Supplemental/Arial Black.ttf'
F_LATIN = '/System/Library/Fonts/Helvetica.ttc'
W, H = 750, 1624
S = 2

C_CARD_TOP = (30, 35, 44)
C_CARD_MID = (21, 25, 32)
C_CARD_BOT = (16, 19, 25)
C_CARD_BORDER = (42, 46, 54)

os.makedirs(OUTDIR, exist_ok=True)


def rrect_mask(w, h, r):
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    return m


def dark_card(w, h, radius=18, border=True, top=None, mid=None, bot=None):
    """返回 RGBA 图，w/h 已含超采样。"""
    top = top or C_CARD_TOP
    mid = mid or C_CARD_MID
    bot = bot or C_CARD_BOT
    mask = rrect_mask(w, h, radius)
    t = np.linspace(0, 1, h).reshape(h, 1, 1)
    a = np.array(top + (245,), np.float32)
    m = np.array(mid + (248,), np.float32)
    b = np.array(bot + (250,), np.float32)
    t1 = np.clip(t / 0.55, 0, 1)
    t2 = np.clip((t - 0.55) / 0.45, 0, 1)
    g = np.repeat(np.repeat((a * (1 - t1) + m * t1) * (1 - t2) + b * t2, w, axis=1), 1, axis=2)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    im.paste(Image.fromarray(g.astype(np.uint8), 'RGBA'), (0, 0), mask)
    if border:
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, outline=C_CARD_BORDER + (255,), width=max(1, int(1.4 * S)))
        d.rounded_rectangle([2 * S, 2 * S, w - 2 * S - 1, h - 2 * S - 1], radius=max(1, radius - 2 * S), outline=(40, 44, 52, 255), width=S)
        # 顶部细高光
        d.line([(radius, 2 * S), (w - radius, 2 * S)], fill=(255, 255, 255, 22), width=S)
    return im


def draw_icon_on(im, draw_fn, cx, cy, size=44, color_top=(238, 202, 142), color_bot=(196, 148, 86), sw=3.2):
    """在 im (2x 画布) 上按逻辑坐标画金色线性图标。"""
    K = 4
    n = size * K
    mask = Image.new('L', (n, n), 0)
    d = ImageDraw.Draw(mask)
    draw_fn(d, 0, 0, K, max(1, int(round(sw * K))))
    grad = np.linspace(0, 1, n).reshape(n, 1)
    rgba = np.zeros((n, n, 4), np.float32)
    for i in range(3):
        rgba[:, :, i] = color_top[i] * (1 - grad) + color_bot[i] * grad
    rgba[:, :, 3] = np.array(mask)
    ic = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), 'RGBA').resize((size * S, size * S), Image.LANCZOS)
    im.alpha_composite(ic, (int(round(cx * S - ic.width / 2)), int(round(cy * S - ic.height / 2))))


# ---------------- 图标绘制函数 ----------------
def icon_chevron(d, ox, oy, K, sw):
    pts = [(ox + 29 * K, oy + 10 * K), (ox + 15 * K, oy + 22 * K), (ox + 29 * K, oy + 34 * K)]
    d.line(pts, fill=255, width=sw, joint='curve')
    for p in pts:
        d.ellipse([p[0] - sw / 2, p[1] - sw / 2, p[0] + sw / 2, p[1] + sw / 2], fill=255)


def icon_trash(d, ox, oy, K, sw):
    L = lambda a, b: (ox + a * K, oy + b * K)
    d.line([L(9, 13), L(35, 13)], fill=255, width=sw)
    d.line([L(16, 13), L(17, 8), L(27, 8), L(28, 13)], fill=255, width=sw)
    d.rounded_rectangle([ox + 12 * K, oy + 16 * K, ox + 32 * K, oy + 37 * K], radius=3 * K, outline=255, width=sw)
    d.line([L(18, 21), L(18, 32)], fill=255, width=sw)
    d.line([L(26, 21), L(26, 32)], fill=255, width=sw)


def icon_mic(d, ox, oy, K, sw):
    L = lambda a, b: (ox + a * K, oy + b * K)
    d.rounded_rectangle([ox + 16 * K, oy + 4 * K, ox + 28 * K, oy + 25 * K], radius=6 * K, outline=255, width=sw)
    d.arc([ox + 9 * K, oy + 12 * K, ox + 35 * K, oy + 30 * K], 0, 180, fill=255, width=sw)
    d.line([L(22, 30), L(22, 37)], fill=255, width=sw)
    d.line([L(14, 37), L(30, 37)], fill=255, width=sw)


def icon_camera(d, ox, oy, K, sw):
    L = lambda a, b: (ox + a * K, oy + b * K)
    d.rounded_rectangle([ox + 5 * K, oy + 13 * K, ox + 39 * K, oy + 36 * K], radius=5 * K, outline=255, width=sw)
    d.line([L(15, 13), L(18, 8), L(27, 8), L(30, 13)], fill=255, width=sw, joint='curve')
    d.ellipse([ox + 15 * K, oy + 16 * K, ox + 30 * K, oy + 31 * K], outline=255, width=sw)
    d.ellipse([ox + 33 * K, oy + 17 * K, ox + 36 * K, oy + 20 * K], fill=255)


def icon_image(d, ox, oy, K, sw):
    L = lambda a, b: (ox + a * K, oy + b * K)
    d.rounded_rectangle([ox + 6 * K, oy + 8 * K, ox + 38 * K, oy + 36 * K], radius=5 * K, outline=255, width=sw)
    d.line([L(9, 30), L(18, 21), L(24, 27), L(30, 20), L(36, 26)], fill=255, width=sw, joint='curve')
    d.ellipse([ox + 25 * K, oy + 13 * K, ox + 31 * K, oy + 19 * K], outline=255, width=sw)


def icon_gift(d, ox, oy, K, sw):
    L = lambda a, b: (ox + a * K, oy + b * K)
    d.line([L(7, 16), L(37, 16)], fill=255, width=sw)
    d.rounded_rectangle([ox + 9 * K, oy + 16 * K, ox + 35 * K, oy + 37 * K], radius=2 * K, outline=255, width=sw)
    d.line([L(22, 16), L(22, 37)], fill=255, width=sw)
    d.line([L(7, 16), L(11, 9), L(22, 9), L(37, 16)], fill=255, width=sw, joint='curve')
    d.arc([ox + 11 * K, oy + 4 * K, ox + 22 * K, oy + 13 * K], 270, 90, fill=255, width=sw)
    d.arc([ox + 22 * K, oy + 4 * K, ox + 33 * K, oy + 13 * K], 90, 270, fill=255, width=sw)


def icon_updown(d, ox, oy, K, sw):
    L = lambda a, b: (ox + a * K, oy + b * K)
    d.ellipse([ox + 4 * K, oy + 14 * K, ox + 26 * K, oy + 36 * K], outline=255, width=sw)
    d.rectangle([ox + 11 * K, oy + 21 * K, ox + 19 * K, oy + 29 * K], outline=255, width=max(2, sw - 4))
    d.line([L(34, 9), L(34, 37)], fill=255, width=sw)
    d.line([L(29, 14), L(34, 8), L(39, 14)], fill=255, width=sw, joint='curve')
    d.line([L(29, 32), L(34, 38), L(39, 32)], fill=255, width=sw, joint='curve')


def icon_clear(d, ox, oy, K, sw):
    L = lambda a, b: (ox + a * K, oy + b * K)
    d.rounded_rectangle([ox + 6 * K, oy + 8 * K, ox + 38 * K, oy + 32 * K], radius=6 * K, outline=255, width=sw)
    d.line([L(16, 32), L(12, 38), L(24, 32)], fill=255, width=sw, joint='curve')
    d.line([L(16, 15), L(28, 26)], fill=255, width=sw)
    d.line([L(28, 15), L(16, 26)], fill=255, width=sw)


def circle_button(size=84):
    bw = size * S
    im = Image.new('RGBA', (bw, bw), (0, 0, 0, 0))
    im.alpha_composite(dark_card(bw, bw, radius=bw // 2))
    return im


def gen_icon_button(name, size, icon_fn, icon_size, sw=3.4, radius=None):
    bw = size * S
    im = Image.new('RGBA', (bw, bw), (0, 0, 0, 0))
    if radius is None:
        im.alpha_composite(dark_card(bw, bw, radius=bw // 2))
    else:
        im.alpha_composite(dark_card(bw, bw, radius=radius * S))
    draw_icon_on(im, icon_fn, size / 2, size / 2, size=icon_size, sw=sw)
    im = im.resize((size, size), Image.LANCZOS)
    save_png(name, im)


# ---------------- 写文件 ----------------
ids = {}


def save_png(name, im):
    path = os.path.join(OUTDIR, name + '.png')
    im.save(path)
    w, h = im.size
    tex_uuid = str(uuid.uuid4())
    sf_uuid = str(uuid.uuid4())
    ids[name] = {'uuid': tex_uuid, 'sf': sf_uuid, 'w': w, 'h': h}
    return path


def write_meta(name, borders=None):
    info = ids[name]
    w, h = info['w'], info['h']
    bt, bb, bl, br = borders if borders else (0, 0, 0, 0)
    meta = {
        "ver": "2.3.7",
        "uuid": info['uuid'],
        "importer": "texture",
        "type": "sprite",
        "wrapMode": "clamp",
        "filterMode": "bilinear",
        "premultiplyAlpha": False,
        "genMipmaps": False,
        "packable": False,
        "width": w,
        "height": h,
        "platformSettings": {},
        "subMetas": {
            name: {
                "ver": "1.0.6",
                "uuid": info['sf'],
                "importer": "sprite-frame",
                "rawTextureUuid": info['uuid'],
                "trimType": "none",
                "trimThreshold": 1,
                "rotated": False,
                "offsetX": 0,
                "offsetY": 0,
                "trimX": 0,
                "trimY": 0,
                "width": w,
                "height": h,
                "rawWidth": w,
                "rawHeight": h,
                "borderTop": bt,
                "borderBottom": bb,
                "borderLeft": bl,
                "borderRight": br,
                "subMetas": {}
            }
        }
    }
    with open(os.path.join(OUTDIR, name + '.png.meta'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


# ============ 1. 背景 chat_bg 750x1624 ============
yy = np.arange(H * S) / S
stops = [(0, (11, 15, 24)), (487, (8, 10, 17)), (H, (5, 6, 10))]
arr = np.zeros((H * S, 3), np.float32)
for ch in range(3):
    arr[:, ch] = np.interp(yy, [s[0] for s in stops], [s[1][ch] for s in stops])
bg = np.repeat(arr[:, None, :], W * S, axis=1)
yy2, xx2 = np.mgrid[0:H * S, 0:W * S].astype(np.float32)
yy2 /= S
xx2 /= S
dx = (xx2 - 375) / (0.70 * 750)
dy = (yy2 - 0.06 * 1624) / (0.42 * 1624)
t = np.clip(1 - np.sqrt(dx * dx + dy * dy), 0, 1) * 0.16
for i, c in enumerate((78, 98, 136)):
    bg[:, :, i] = bg[:, :, i] * (1 - t) + c * t
dx = (xx2 - 375) / (0.80 * 750)
dy = (yy2 - 0.86 * 1624) / (0.40 * 1624)
t = np.clip(1 - np.sqrt(dx * dx + dy * dy), 0, 1) * 0.05
for i, c in enumerate((226, 170, 90)):
    bg[:, :, i] = bg[:, :, i] * (1 - t) + c * t
dx = (xx2 - 375) / (1.20 * 750)
dy = (yy2 - 0.42 * 1624) / (0.90 * 1624)
r = np.sqrt(dx * dx + dy * dy)
v = np.clip((r - 0.40) / 0.60, 0, 1) * 0.55
bg *= (1 - v[:, :, None])
canvas = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), 'RGB').convert('RGBA')


def watermark(text, fpath, fsize, pos, angle, alpha, index=0):
    f = ImageFont.truetype(fpath, fsize * S)
    layer = Image.new('L', (fsize * S * (len(text) + 1), int(fsize * S * 1.6)), 0)
    d = ImageDraw.Draw(layer)
    d.text((0, 0), text, font=f, fill=255, index=index)
    layer = layer.crop(layer.getbbox())
    layer = layer.rotate(angle, expand=True, resample=Image.BICUBIC)
    col = Image.new('RGBA', layer.size, (255, 255, 255, 0))
    col.putalpha(layer.point(lambda v: int(v * alpha)))
    canvas.alpha_composite(col, (int(pos[0] * S), int(pos[1] * S)))


watermark('NG', F_LATIN_BLACK, 640, (-118, -138), 11, 0.030)
watermark('POKER', F_LATIN, 300, (286, 1340), 8, 0.015, index=1)
rng = np.random.default_rng(7)
noise = (rng.normal(0, 1, (H // 2, W // 2)) * 6).astype(np.int16)
narr = np.clip(128 + noise, 0, 255).astype(np.uint8)
nimg = Image.fromarray(np.stack([narr] * 3, -1), 'RGB').resize((W * S, H * S), Image.BILINEAR)
a_c = np.array(canvas).astype(np.float32)
a_n = np.array(nimg).astype(np.float32)
a_c[:, :, :3] = a_c[:, :, :3] * 0.95 + a_n * 0.05
bg_im = Image.fromarray(np.clip(a_c, 0, 255).astype(np.uint8), 'RGBA').convert('RGB').resize((W, H), Image.LANCZOS)
save_png('chat_bg', bg_im)
write_meta('chat_bg')

# ============ 2. 底部面板 chat_panel 750x252 ============
PW, PH = 750, 252
ps = S
pmask = Image.new('L', (PW * ps, PH * ps), 0)
ImageDraw.Draw(pmask).rounded_rectangle([0, 0, PW * ps - 1, PH * ps + 80 * ps], radius=26 * ps, fill=255)
t = np.linspace(0, 1, PH * ps).reshape(PH * ps, 1, 1)
a = np.array((16, 20, 28, 238), np.float32)
b = np.array((8, 10, 15, 250), np.float32)
pf = Image.fromarray(np.repeat(np.repeat(a * (1 - t) + b * t, PW * ps, axis=1), 1, axis=2).astype(np.uint8), 'RGBA')
pim = Image.new('RGBA', (PW * ps, PH * ps), (0, 0, 0, 0))
pim.paste(pf, (0, 0), pmask)
pd = ImageDraw.Draw(pim)
for i in range((PW - 48) * ps):
    xx = 24 * ps + i
    tt = i / max(1, (PW - 48) * ps - 1)
    alpha = int(18 + 55 * math.sin(math.pi * tt) ** 0.7)
    pd.line([(xx, 0), (xx, ps)], fill=(255, 255, 255, alpha), width=ps)
pim = pim.resize((PW, PH), Image.LANCZOS)
save_png('chat_panel', pim)
write_meta('chat_panel')

# ============ 3. 圆形导航钮 84x84（返回/删除） ============
gen_icon_button('chat_nav_back', 84, icon_chevron, 42, sw=3.6)
gen_icon_button('chat_nav_delete', 84, icon_trash, 40, sw=3.2)
# ============ 4. 语音钮 84x84 圆角方 + 麦克风 ============
gen_icon_button('chat_btn_voice', 84, icon_mic, 42, sw=3.2, radius=18)
# ============ 5. 五个功能按钮 90x90 ============
gen_icon_button('chat_btn_photo', 90, icon_camera, 44, sw=3.0, radius=18)
gen_icon_button('chat_btn_image', 90, icon_image, 44, sw=3.0, radius=18)
gen_icon_button('chat_btn_gift', 90, icon_gift, 44, sw=3.0, radius=18)
gen_icon_button('chat_btn_updown', 90, icon_updown, 44, sw=3.0, radius=18)
gen_icon_button('chat_btn_clear', 90, icon_clear, 44, sw=3.0, radius=18)

# ============ 6. 通用深色卡片 chat_card 120x120（九宫格 border 26） ============
card = dark_card(120 * S, 120 * S, radius=18 * S)
card = card.resize((120, 120), Image.LANCZOS)
save_png('chat_card', card)
write_meta('chat_card', (26, 26, 26, 26))

# ============ 7. 发送按钮 chat_btn_send 138x84 ============
sw_, sh_ = 138, 84
bw, bh = sw_ * S, sh_ * S
smask = rrect_mask(bw, bh, 16 * S)
t = np.linspace(0, 1, bh).reshape(bh, 1)
c0 = np.array((247, 212, 134), np.float32)
c1 = np.array((236, 184, 87), np.float32)
c2 = np.array((215, 154, 51), np.float32)
ga = np.where(t <= 0.42, c0 + (c1 - c0) * (t / 0.42), c1 + (c2 - c1) * np.clip((t - 0.42) / 0.58, 0, 1))
send_fill = np.repeat(np.repeat(ga[:, None, :], bw, axis=1), 1, axis=2)
send_rgba = np.concatenate([send_fill, np.full((bh, bw, 1), 255, np.float32)], axis=2).astype(np.uint8)
send_im = Image.new('RGBA', (bw, bh), (0, 0, 0, 0))
send_im.paste(Image.fromarray(send_rgba, 'RGBA'), (0, 0), smask)
sd = ImageDraw.Draw(send_im)
sd.rounded_rectangle([3 * S, 3 * S, bw - 3 * S, bh - 3 * S], radius=14 * S, outline=(255, 246, 216, 150), width=S)
sd.rounded_rectangle([2 * S, 2 * S, bw - 2 * S, bh - 2 * S], radius=14 * S, outline=(160, 100, 20, 60), width=int(2 * S))
sd.line([(8 * S, 6 * S), (bw - 8 * S, 6 * S)], fill=(255, 248, 220, 190), width=S)
send_im = send_im.resize((sw_, sh_), Image.LANCZOS)
save_png('chat_btn_send', send_im)
write_meta('chat_btn_send')

# ============ 8. 右侧红气泡 chat_bubble_right 192x128（九宫格 border 28） ============
rbg = Image.new('RGBA', (192 * S, 128 * S), (0, 0, 0, 0))
rmask = rrect_mask(192 * S, 128 * S, 20 * S)
t = np.linspace(0, 1, 128 * S).reshape(128 * S, 1, 1)
a = np.array((241, 42, 50, 255), np.float32)
m = np.array((212, 20, 29, 255), np.float32)
b = np.array((158, 10, 19, 255), np.float32)
t1 = np.clip(t / 0.55, 0, 1)
t2 = np.clip((t - 0.55) / 0.45, 0, 1)
g = np.repeat(np.repeat((a * (1 - t1) + m * t1) * (1 - t2) + b * t2, 192 * S, axis=1), 1, axis=2)
rbg.paste(Image.fromarray(g.astype(np.uint8), 'RGBA'), (0, 0), rmask)
rd = ImageDraw.Draw(rbg)
rd.rounded_rectangle([0, 0, 192 * S - 1, 128 * S - 1], radius=20 * S, outline=(255, 150, 120, 70), width=int(1.4 * S))
rd.rounded_rectangle([2 * S, 2 * S, 192 * S - 2 * S, 128 * S - 2 * S], radius=18 * S, outline=(255, 255, 255, 28), width=S)
rbg = rbg.resize((192, 128), Image.LANCZOS)
save_png('chat_bubble_right', rbg)
write_meta('chat_bubble_right', (28, 28, 28, 28))

# 写各 meta
for name, borders in [('chat_nav_back', None), ('chat_nav_delete', None), ('chat_btn_voice', None),
                      ('chat_btn_photo', None), ('chat_btn_image', None), ('chat_btn_gift', None),
                      ('chat_btn_updown', None), ('chat_btn_clear', None)]:
    write_meta(name, borders)

with open('/tmp/chat_ids.json', 'w', encoding='utf-8') as f:
    json.dump(ids, f, ensure_ascii=False, indent=2)

# 目录 meta
folder_meta = OUTDIR + '.meta'
if not os.path.exists(folder_meta):
    with open(folder_meta, 'w', encoding='utf-8') as f:
        json.dump({"ver": "1.1.3", "uuid": str(uuid.uuid4()), "importer": "folder", "isBundle": False,
                   "bundleName": "", "priority": 1, "compressionType": {}, "optimizeHotUpdate": {},
                   "inlineSpriteFrames": {}, "isRemoteBundle": {}, "subMetas": {}}, f, ensure_ascii=False, indent=2)
print('generated', len(ids), 'assets to', OUTDIR)