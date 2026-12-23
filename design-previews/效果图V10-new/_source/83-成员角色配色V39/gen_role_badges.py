#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""我的成员列表 · ID 下方角色类型配色效果图生成脚本。"""
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path('/Volumes/SSD/qing')
PREV = ROOT / 'design-previews/效果图V10-new/83-成员角色配色V39'
ORIG = PREV / '00-原图-带标注.png'
PINGFANG = '/System/Library/AssetsV2/com_apple_MobileAsset_Font8/86ba2c91f017a3749571a82f2c6d890ac7ffb2fb.asset/AssetData/PingFang.ttc'
INDEX_REG, INDEX_MED, INDEX_SEMI = 3, 7, 11

# 角色配色：亮字 / 描边 / 胶囊上渐变 / 下渐变 / 外发光 / 头像下文字
ROLE_STYLE = {
    '大盟主': dict(text=(255, 230, 160), border=(242, 190, 82), top=(104, 67, 16), bot=(34, 20, 8),
                   glow=(255, 204, 84), label=(255, 216, 130)),
    '盟主':   dict(text=(255, 168, 200), border=(240, 92, 154), top=(102, 27, 57), bot=(34, 11, 21),
                   glow=(255, 95, 150), label=(255, 158, 192)),
    '群主':   dict(text=(255, 190, 136), border=(248, 136, 66), top=(104, 50, 18), bot=(34, 18, 10),
                   glow=(255, 145, 70), label=(255, 184, 128)),
    '管理员': dict(text=(222, 198, 255), border=(174, 130, 250), top=(64, 41, 109), bot=(22, 15, 36),
                   glow=(170, 120, 255), label=(214, 188, 255)),
    '合伙人': dict(text=(158, 243, 250), border=(68, 208, 226), top=(18, 75, 87), bot=(9, 24, 31),
                   glow=(70, 220, 235), label=(142, 238, 246)),
    '玩家':   dict(text=(230, 235, 242), border=(142, 156, 174), top=(64, 70, 82), bot=(24, 27, 32),
                   glow=(150, 165, 185), label=(205, 213, 224)),
}

ROWS = [
    dict(role='大盟主', id_text='ID: 856233', id_top=461, badge_cy=492.0, label_cy=513.0, id_erase=(456, 510), label_erase=(503, 526)),
    dict(role='盟主',   id_text='ID: 628902', id_top=637, badge_cy=668.5, label_cy=688.5, id_erase=(632, 687), label_erase=(676, 701)),
    dict(role='群主',   id_top=None, badge_cy=844.5, label_cy=864.0, id_erase=None, label_erase=(851, 877)),
    dict(role='管理员', id_top=None, badge_cy=1020.5, label_cy=1040.0, id_erase=None, label_erase=(1027, 1053)),
    dict(role='合伙人', id_top=None, badge_cy=1196.5, label_cy=1216.0, id_erase=None, label_erase=(1203, 1229)),
    dict(role='玩家',   id_top=None, badge_cy=1372.5, label_cy=1392.0, id_erase=None, label_erase=(1379, 1405)),
]

BADGE_LEFT = 157.0
LABEL_CX = 101.0
TEXT_LEFT = 157.0


def load_base():
    rgb = cv2.cvtColor(cv2.imread(str(ORIG), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    b, g, r = [c.astype(np.int16) for c in cv2.split(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))]
    mask = ((g - r > 6) & (g - b > 16) & (g > 35)).astype(np.uint8) * 255
    roi = np.zeros(mask.shape, np.uint8)
    roi[452:513, 125:285] = 255
    roi[640:694, 130:265] = 255
    mask = cv2.bitwise_and(mask, roi)
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    bgr = cv2.inpaint(bgr, mask, 3, cv2.INPAINT_TELEA)
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def fill_rect_bg(arr, x0, y0, x1, y1):
    """用左右两侧干净像素按行插值，填平被擦除区域（保留行的纵向渐变）。"""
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


def add_rgba(a, b):
    """alpha 合成（float 0-255）。"""
    out = np.zeros((a.shape[0], a.shape[1], 4), np.float32)
    a = a.astype(np.float32)
    b = b.astype(np.float32)
    aa = a[..., 3:4] / 255.0
    ba = b[..., 3:4] / 255.0
    out_a = ba + aa * (1.0 - ba)
    rgb = (b[..., :3] * ba + a[..., :3] * aa * (1.0 - ba)) / np.maximum(out_a, 1e-5)
    out[..., :3] = rgb
    out[..., 3:4] = out_a * 255.0
    return np.clip(out, 0, 255).round().astype(np.uint8)


def render_badge(role, ss=2):
    """在 2x 叠加层分辨率下渲染单个胶囊身份牌，返回 (RGBA Image, glow_pad)。"""
    st = ROLE_STYLE[role]
    font = ImageFont.truetype(PINGFANG, 17 * ss, index=INDEX_SEMI)
    tw = font.getlength(role)
    pad_l = 8 * ss
    dot = 5 * ss
    gap = 4 * ss
    pad_r = 8 * ss
    w = int(round(pad_l + dot + gap + tw + pad_r))
    h = 25 * ss
    gp = 8 * ss
    W, H = w + gp * 2, h + gp * 2

    # 外发光
    glow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gc = st['glow']
    gd.rounded_rectangle((gp, gp, gp + w - 1, gp + h - 1), radius=h / 2.0, fill=gc + (140,))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=4.5 * ss / 2.0))

    # 胶囊渐变填充
    grad = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    gpx = grad.load()
    top, bot = st['top'], st['bot']
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(round(top[i] * (1 - t) + bot[i] * t)) for i in range(3)) + (245,)
        for x in range(w):
            gpx[x, y] = c
    mask = Image.new('L', (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=h / 2.0, fill=255)
    grad.putalpha(mask)

    pill = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    pill.alpha_composite(glow, (0, 0))
    pill.alpha_composite(grad, (gp, gp))
    d = ImageDraw.Draw(pill)
    # 描边
    bw = max(2, int(round(1.2 * ss)))
    d.rounded_rectangle((gp, gp, gp + w - 1, gp + h - 1), radius=h / 2.0, outline=st['border'] + (240,), width=bw)
    # 顶部内高光
    d.arc((gp + 2 * ss, gp + 1, gp + w - 2 * ss, gp + h - 1), 200, 340, fill=(255, 255, 255, 55), width=max(1, ss // 2))
    # 左侧小菱形
    cx, cy = gp + pad_l + dot / 2.0, gp + h / 2.0
    r = dot * 0.40
    d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=st['text'] + (255,))
    # 文字（轻微阴影 + 亮色字）
    tx, ty = gp + pad_l + dot + gap, gp + h / 2.0
    d.text((tx, ty + 1 * ss), role, font=font, fill=(0, 0, 0, 90), anchor='lm')
    d.text((tx, ty), role, font=font, fill=st['text'] + (255,), anchor='lm')
    return pill, gp


def draw_badge(overlay, role, left, cy, ss=2):
    pill, gp = render_badge(role, ss)
    x = int(round(left * ss - gp))
    y = int(round(cy * ss - pill.height / 2.0))
    overlay.alpha_composite(pill, (x, y))


def draw_under_avatar_label(overlay, role, cx, cy, ss=2):
    st = ROLE_STYLE[role]
    font = ImageFont.truetype(PINGFANG, 20 * ss, index=INDEX_MED)
    d = ImageDraw.Draw(overlay)
    x, y = cx * ss, cy * ss
    d.text((x, y + 1 * ss), role, font=font, fill=(0, 0, 0, 110), anchor='mm')
    d.text((x, y), role, font=font, fill=st['label'] + (255,), anchor='mm')


def draw_id(overlay, text, left, top, ss=2):
    font = ImageFont.truetype(PINGFANG, 19 * ss, index=INDEX_REG)
    d = ImageDraw.Draw(overlay)
    bbox = font.getbbox(text)
    x = left * ss
    y = top * ss - bbox[1]
    d.text((x, y), text, font=font, fill=(198, 194, 192, 255))


def compose_main(base_arr):
    arr = base_arr.copy()
    # 擦除旧 ID / 旧身份牌 / 头像下旧身份文字
    for row in ROWS:
        cy = row['badge_cy']
        if row['id_erase']:
            y0, y1 = row['id_erase']
            fill_rect_bg(arr, 146, y0, 288, y1)
        else:
            fill_rect_bg(arr, 146, cy - 17, 288, cy + 17)
        ly0, ly1 = row['label_erase']
        fill_rect_bg(arr, 58, ly0, 150, ly1)

    base = Image.fromarray(arr, 'RGB').convert('RGBA')
    ss = 2
    overlay = Image.new('RGBA', (base.width * ss, base.height * ss), (0, 0, 0, 0))
    for row in ROWS:
        if row.get('id_text'):
            draw_id(overlay, row['id_text'], TEXT_LEFT, row['id_top'], ss)
        draw_badge(overlay, row['role'], BADGE_LEFT, row['badge_cy'], ss)
        draw_under_avatar_label(overlay, row['role'], LABEL_CX, row['label_cy'], ss)

    overlay_1x = overlay.resize(base.size, Image.LANCZOS)
    out = Image.alpha_composite(base, overlay_1x).convert('RGB')
    out.save(PREV / '01-我的成员-角色配色效果图.png')
    return out


def compose_legend():
    """角色配色总览（2x 大图展示）。"""
    W, H = 900, 760
    bg = Image.new('RGB', (W, H), (12, 6, 8))
    # 背景细红晕
    grad = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for yy in range(H):
        a = int(28 * (1 - yy / H))
        gd.line((0, yy, W, yy), fill=(140, 20, 30, a))
    bg = Image.alpha_composite(bg.convert('RGBA'), grad).convert('RGBA')
    d = ImageDraw.Draw(bg)
    f_title = ImageFont.truetype(PINGFANG, 40, index=INDEX_SEMI)
    f_sub = ImageFont.truetype(PINGFANG, 20, index=INDEX_REG)
    f_role = ImageFont.truetype(PINGFANG, 24, index=INDEX_MED)
    f_hex = ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', 18, index=0) if Path('/System/Library/Fonts/Menlo.ttc').exists() else f_sub
    f_note = ImageFont.truetype(PINGFANG, 18, index=INDEX_REG)

    d.text((48, 38), '我的成员 · 角色配色总览', font=f_title, fill=(255, 222, 150))
    d.text((50, 94), 'ID 下方身份牌统一胶囊化，6 种角色用不同色系区分；头像下身份文字同步着色。', font=f_sub, fill=(190, 184, 184))

    order = ['大盟主', '盟主', '群主', '管理员', '合伙人', '玩家']
    notes = {
        '大盟主': '联盟总群主 · 最高权限',
        '盟主': '已入盟俱乐部创建者',
        '群主': '未入盟俱乐部创建者',
        '管理员': '俱乐部管理身份',
        '合伙人': '代理 / 合伙人',
        '玩家': '普通成员 · 中性银灰',
    }
    y = 150
    for role in order:
        st = ROLE_STYLE[role]
        # 模拟成员行暗底
        d.rounded_rectangle((48, y, W - 48, y + 88), radius=16, fill=(22, 12, 14, 255), outline=(86, 34, 40), width=1)
        # 2x 身份牌
        pill, gp = render_badge(role, ss=2)
        bg.alpha_composite(pill, (66 - gp, y + 44 - pill.height // 2))
        # 角色名与说明
        d.text((360, y + 22), role, font=f_role, fill=st['text'])
        d.text((360, y + 54), notes[role], font=f_note, fill=(175, 172, 174))
        # 色块与色值
        hexv = '#%02X%02X%02X' % st['border']
        d.rounded_rectangle((700, y + 30, 728, y + 58), radius=6, fill=st['border'])
        d.text((742, y + 36), hexv, font=f_hex, fill=(205, 202, 204))
        y += 98
    bg.convert('RGB').save(PREV / '02-角色配色总览.png')


def compose_detail(out):
    # 左侧原图（去绿圈前）与效果图局部放大，便于对比
    orig = Image.open(ORIG).convert('RGB')
    box = (40, 405, 400, 935)
    a = orig.crop(box).resize((720, 1060), Image.LANCZOS)
    b = out.crop(box).resize((720, 1060), Image.LANCZOS)
    sheet = Image.new('RGB', (1480, 1120), (12, 6, 8))
    sheet.paste(a, (10, 50))
    sheet.paste(b, (750, 50))
    d = ImageDraw.Draw(sheet)
    f = ImageFont.truetype(PINGFANG, 26, index=INDEX_SEMI)
    d.text((20, 12), '原图（带标注）', font=f, fill=(200, 190, 185))
    d.text((760, 12), '新角色配色（局部 2x 放大）', font=f, fill=(255, 222, 150))
    sheet.save(PREV / '03-角色徽章-局部对比.png')


if __name__ == '__main__':
    base = load_base()
    out = compose_main(base)
    compose_legend()
    compose_detail(out)
    print('done', out.size)