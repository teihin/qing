#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""我的成员列表 · 角色牌移到头像下方、状态牌移到 ID 下方（效果图）。"""
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path('/Volumes/SSD/qing')
PREV = ROOT / 'design-previews/效果图V10-new/84-成员角色配色V40'
ORIG = PREV / '00-原图-带标注.png'
PINGFANG = '/System/Library/AssetsV2/com_apple_MobileAsset_Font8/86ba2c91f017a3749571a82f2c6d890ac7ffb2fb.asset/AssetData/PingFang.ttc'
INDEX_REG, INDEX_MED, INDEX_SEMI = 3, 7, 11

ROLE_STYLE = {
    '大盟主': dict(text=(255, 230, 160), border=(242, 190, 82), top=(104, 67, 16), bot=(34, 20, 8),
                   glow=(255, 204, 84)),
    '盟主':   dict(text=(255, 168, 200), border=(240, 92, 154), top=(102, 27, 57), bot=(34, 11, 21),
                   glow=(255, 95, 150)),
    '群主':   dict(text=(255, 190, 136), border=(248, 136, 66), top=(104, 50, 18), bot=(34, 18, 10),
                   glow=(255, 145, 70)),
    '管理员': dict(text=(222, 198, 255), border=(174, 130, 250), top=(64, 41, 109), bot=(22, 15, 36),
                   glow=(170, 120, 255)),
    '合伙人': dict(text=(158, 243, 250), border=(68, 208, 226), top=(18, 75, 87), bot=(9, 24, 31),
                   glow=(70, 220, 235)),
    '玩家':   dict(text=(230, 235, 242), border=(142, 156, 174), top=(64, 70, 82), bot=(24, 27, 32),
                   glow=(150, 165, 185)),
}

ROWS = [
    dict(role='大盟主', id_text='ID: 856233', id_top=461, badge_cy=492.0, role_cy=513.0,
         id_erase=(456, 512), av_erase=(496, 562), status_crop=(73, 531, 130, 558)),
    dict(role='盟主', id_text='ID: 628902', id_top=637, badge_cy=668.5, role_cy=691.0,
         id_erase=(632, 690), av_erase=(672, 738), status_crop=(67, 707, 136, 734)),
    dict(role='群主', id_top=None, badge_cy=844.5, role_cy=868.0,
         id_erase=None, av_erase=(848, 913), status_crop=(67, 883, 136, 910)),
    dict(role='管理员', id_top=None, badge_cy=1020.5, role_cy=1044.0,
         id_erase=None, av_erase=(1024, 1089), status_crop=(67, 1059, 136, 1086)),
    dict(role='合伙人', id_top=None, badge_cy=1196.5, role_cy=1220.0,
         id_erase=None, av_erase=(1200, 1265), status_crop=(67, 1235, 136, 1262)),
    dict(role='玩家', id_top=None, badge_cy=1372.5, role_cy=1396.0,
         id_erase=None, av_erase=(1376, 1441), status_crop=(67, 1411, 136, 1438)),
]

ROLE_CX = 101.0
ID_LEFT = 157.0


def fill_rect_bg(arr, x0, y0, x1, y1):
    h, w = arr.shape[:2]
    x0, x1 = max(0, int(x0)), min(w, int(x1))
    y0, y1 = max(0, int(y0)), min(h, int(y1))
    left_strip = arr[y0:y1, max(0, x0 - 6):x0].astype(np.float32)
    right_strip = arr[y0:y1, x1:min(w, x1 + 6)].astype(np.float32)
    left_col = np.median(left_strip, axis=1) if left_strip.size else np.zeros((y1 - y0, 3), np.float32)
    right_col = np.median(right_strip, axis=1) if right_strip.size else left_col
    xs = np.linspace(0.0, 1.0, x1 - x0, dtype=np.float32)[None, :, None]
    fill = left_col[:, None, :] * (1.0 - xs) + right_col[:, None, :] * xs
    arr[y0:y1, x0:x1] = np.clip(fill, 0, 255).round().astype(np.uint8)


def render_badge(role, ss=2):
    st = ROLE_STYLE[role]
    font = ImageFont.truetype(PINGFANG, 17 * ss, index=INDEX_SEMI)
    tw = font.getlength(role)
    pad_l, dot, gap, pad_r = 8 * ss, 5 * ss, 4 * ss, 8 * ss
    w = int(round(pad_l + dot + gap + tw + pad_r))
    h = 25 * ss
    gp = 8 * ss
    W, H = w + gp * 2, h + gp * 2

    glow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle((gp, gp, gp + w - 1, gp + h - 1), radius=h / 2.0, fill=st['glow'] + (140,))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=4.5 * ss / 2.0))

    grad = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    gpx = grad.load()
    top, bot = st['top'], st['bot']
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(round(top[i] * (1 - t) + bot[i] * t)) for i in range(3)) + (250,)
        for x in range(w):
            gpx[x, y] = c
    mask = Image.new('L', (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=h / 2.0, fill=255)
    grad.putalpha(mask)

    pill = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    pill.alpha_composite(glow, (0, 0))
    pill.alpha_composite(grad, (gp, gp))
    d = ImageDraw.Draw(pill)
    bw = max(2, int(round(1.2 * ss)))
    d.rounded_rectangle((gp, gp, gp + w - 1, gp + h - 1), radius=h / 2.0, outline=st['border'] + (245,), width=bw)
    d.arc((gp + 2 * ss, gp + 1, gp + w - 2 * ss, gp + h - 1), 200, 340, fill=(255, 255, 255, 55), width=max(1, ss // 2))
    cx, cy = gp + pad_l + dot / 2.0, gp + h / 2.0
    r = dot * 0.40
    d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=st['text'] + (255,))
    tx, ty = gp + pad_l + dot + gap, gp + h / 2.0
    d.text((tx, ty + 1 * ss), role, font=font, fill=(0, 0, 0, 90), anchor='lm')
    d.text((tx, ty), role, font=font, fill=st['text'] + (255,), anchor='lm')
    return pill, gp


def draw_badge(overlay, role, cx, cy, ss=2):
    pill, gp = render_badge(role, ss)
    x = int(round(cx * ss - pill.width / 2.0))
    y = int(round(cy * ss - pill.height / 2.0))
    overlay.alpha_composite(pill, (x, y))


def draw_id(overlay, text, left, top, ss=2):
    font = ImageFont.truetype(PINGFANG, 19 * ss, index=INDEX_REG)
    d = ImageDraw.Draw(overlay)
    bbox = font.getbbox(text)
    d.text((left * ss, top * ss - bbox[1]), text, font=font, fill=(198, 194, 192, 255))


def rounded_mask(w, h, ss=4):
    m = Image.new('L', (w * ss, h * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius=(h * ss) / 2.0, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def extract_status_pill(orig_rgb, crop_box):
    x0, y0, x1, y1 = crop_box
    crop = orig_rgb.crop((x0, y0, x1, y1)).convert('RGBA')
    mask = rounded_mask(crop.width, crop.height)
    crop.putalpha(mask)
    return crop


def compose_main(orig, role_override=None, outname='01-我的成员-角色配色效果图.png'):
    # 清理绿色手绘标注
    rgb = np.array(orig.convert('RGB'))
    b, g, r = [c.astype(np.int16) for c in cv2.split(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))]
    mask = ((g - r > 6) & (g - b > 16) & (g > 35)).astype(np.uint8) * 255
    roi = np.zeros(mask.shape, np.uint8)
    roi[452:513, 125:285] = 255
    roi[640:694, 130:265] = 255
    mask = cv2.bitwise_and(mask, roi)
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
    bgr = cv2.inpaint(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), mask, 3, cv2.INPAINT_TELEA)
    arr = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

    # 先取出原状态胶囊（从干净原图裁切，保持原版状态样式）
    pills = []
    for row in ROWS:
        x0, y0, x1, y1 = row['status_crop']
        pills.append(extract_status_pill(orig, (x0, y0, x1, y1)))

    # 擦除旧 ID 下方身份牌、头像下方的身份文字与原状态胶囊
    for row in ROWS:
        cy = row['badge_cy']
        if row['id_erase']:
            y0, y1 = row['id_erase']
            fill_rect_bg(arr, 146, y0, 288, y1)
        else:
            fill_rect_bg(arr, 146, cy - 17, 288, cy + 17)
        ay0, ay1 = row['av_erase']
        fill_rect_bg(arr, 58, ay0, 149, ay1)

    base = Image.fromarray(arr, 'RGB').convert('RGBA')
    ss = 2
    overlay = Image.new('RGBA', (base.width * ss, base.height * ss), (0, 0, 0, 0))

    # ID 被标注遮挡的两行重绘
    for row in ROWS:
        if row.get('id_text'):
            draw_id(overlay, row['id_text'], ID_LEFT, row['id_top'], ss)

    # 角色彩色牌 -> 头像下方；状态胶囊 -> 原角色牌位置（ID 下方）
    roles = role_override or [row['role'] for row in ROWS]
    for row, role, pill in zip(ROWS, roles, pills):
        draw_badge(overlay, role, ROLE_CX, row['role_cy'], ss)

    overlay_1x = overlay.resize(base.size, Image.LANCZOS)
    base = Image.alpha_composite(base, overlay_1x)

    for row, pill in zip(ROWS, pills):
        # 状态胶囊可见描边左边界对齐 ID 左边界 157，裁切含 2px 留边
        left = 155
        top = int(round(row['badge_cy'] - pill.height / 2.0))
        base.alpha_composite(pill, (left, top))

    out = base.convert('RGB')
    out.save(PREV / outname)
    return out


def compose_detail(orig, out):
    box = (40, 405, 400, 935)
    a = orig.crop(box).resize((720, 1060), Image.LANCZOS)
    b = out.crop(box).resize((720, 1060), Image.LANCZOS)
    sheet = Image.new('RGB', (1480, 1120), (12, 6, 8))
    sheet.paste(a, (10, 50))
    sheet.paste(b, (750, 50))
    d = ImageDraw.Draw(sheet)
    f = ImageFont.truetype(PINGFANG, 26, index=INDEX_SEMI)
    d.text((20, 12), '原图（角色在 ID 下 · 状态在头像下）', font=f, fill=(200, 190, 185))
    d.text((760, 12), '新布局（角色牌在头像下 · 状态在 ID 下）', font=f, fill=(255, 222, 150))
    sheet.save(PREV / '02-角色徽章-局部对比.png')


if __name__ == '__main__':
    orig = Image.open(ORIG).convert('RBG' if False else 'RGB')
    out = compose_main(orig)
    compose_main(orig, ['大盟主', '玩家', '玩家', '玩家', '玩家', '玩家'], '03-我的成员-真实身份布局.png')
    compose_detail(orig, out)
    print('done', out.size)