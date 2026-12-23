#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 V42 切图 + 动态文本 合成三页 1:1 预览，输出到预览目录。"""
import os, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = '/Volumes/SSD/qing'
PREV = os.path.join(ROOT, 'design-previews/效果图V10-new/86-奖池面板V42')
D = os.path.join(ROOT, 'assets/V10/81-奖池面板V42')
W, H = 1088, 1445

def load(name):
    return Image.open(os.path.join(D, name)).convert('RGBA')

# 解析 fnt
fnt_lines = open(os.path.join(D, 'jp_digits.fnt'), encoding='utf-8').read().splitlines()
glyph = {}
for ln in fnt_lines:
    if ln.startswith('char '):
        kv = dict(x.split('=') for x in ln.split()[1:])
        glyph[chr(int(kv['id']))] = {k: int(v) for k, v in kv.items()}
atlas = load('jp_digits.png')
FNT_SIZE = 112
# 数字 0 的墨迹上下界
def glyph_bbox_ink():
    a = np.array(atlas)[..., 3]
    g = glyph['0']
    sub = a[g['y']:g['y'] + g['height'], g['x']:g['x'] + g['width']]
    ys, xs = np.where(sub > 90)
    return ys.min(), ys.max() + 1
INK_TOP, INK_BOT = glyph_bbox_ink()
INK_CENTER = (INK_TOP + INK_BOT) / 2.0


def render_digits(text, fs):
    scale = fs / float(FNT_SIZE)
    # 先计算总宽
    advs = [glyph[ch]['xadvance'] for ch in text if ch in glyph]
    total_w = int(round(sum(advs) * scale)) + 4
    total_h = int(round(atlas.height * scale)) + 4
    canvas = Image.new('RGBA', (total_w, total_h), (0, 0, 0, 0))
    pen = 0.0
    for ch in text:
        if ch not in glyph:
            continue
        g = glyph[ch]
        tile = atlas.crop((g['x'], g['y'], g['x'] + g['width'], g['y'] + g['height']))
        tw = max(1, int(round(tile.width * scale)))
        th = max(1, int(round(tile.height * scale)))
        tile = tile.resize((tw, th), Image.LANCZOS)
        canvas.alpha_composite(tile, (int(round(pen)), 0))
        pen += g['xadvance'] * scale
    return canvas, scale


def paste_digits(base, text, fs, cx=None, cy=None, right=None, left=None, alpha_bbox=True):
    img, scale = render_digits(text, fs)
    a = np.array(img)[..., 3]
    ys, xs = np.where(a > 60)
    if len(xs) == 0:
        return
    ix0, ix1, iy0, iy1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    if right is not None:
        dx = right - ix1
    elif left is not None:
        dx = left - ix0
    else:
        dx = cx - (ix0 + ix1) / 2.0
    if cy is not None:
        dy = cy - (iy0 + iy1) / 2.0
    else:
        dy = 0
    # crop to nonzero bbox plus margin
    pad = 2
    x0 = max(0, ix0 - pad); y0 = max(0, iy0 - pad); x1 = min(img.width, ix1 + pad); y1 = min(img.height, iy1 + pad)
    piece = img.crop((x0, y0, x1, y1))
    base.alpha_composite(piece, (int(round(dx + x0)), int(round(dy + y0))))


PING = os.path.join(ROOT, 'assets/font/PingFF.ttf')

def draw_text(base, text, font_path, fs, cx=None, cy=None, fill=(247, 204, 112, 255), right=None, left=None, stroke=0, stroke_fill=(40, 22, 4, 255)):
    f = ImageFont.truetype(font_path, fs)
    tmp = Image.new('RGBA', (10, 10))
    d = ImageDraw.Draw(tmp)
    bb = d.textbbox((0, 0), text, font=f, stroke_width=stroke)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    img = Image.new('RGBA', (tw + 8, th + 8), (0, 0, 0, 0))
    dd = ImageDraw.Draw(img)
    dd.text((4 - bb[0], 4 - bb[1]), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    a = np.array(img)[..., 3]; ys, xs = np.where(a > 40)
    ix0, ix1, iy0, iy1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    if right is not None: dx = right - ix1
    elif left is not None: dx = left - ix0
    else: dx = cx - (ix0 + ix1) / 2
    if cy is not None: dy = cy - (iy0 + iy1) / 2
    else: dy = 0
    base.alpha_composite(img, (int(round(dx)), int(round(dy))))


def make_base(page):
    base = Image.new('RGBA', (W, H), (0, 0, 0, 255))
    base.alpha_composite(load('jp_panel_bg.png'))
    base.alpha_composite(load('jp_title.png'), (270, 112))
    centers = [(221, 343), (546, 343), (869, 343)]
    for i, (cx, cy) in enumerate(centers):
        st = 'on' if i == page else 'off'
        tab = load('jp_tab_%d_%s.png' % (i, st))
        base.alpha_composite(tab, (int(cx - tab.width / 2), int(cy - tab.height / 2)))
    return base


def page0():
    b = make_base(0)
    b.alpha_composite(load('jp_hero_overview.png'), (52, 395))
    b.alpha_composite(load('jp_section_overview.png'), (115, 690))
    boxes = [(52, 780), (547, 780), (52, 889), (547, 889), (52, 997), (547, 997)]
    for i, (x, y) in enumerate(boxes):
        b.alpha_composite(load('jp_tier_%d.png' % i), (x, y))
    b.alpha_composite(load('jp_rule_overview.png'), (52, 1112))
    # 动态数字：总金额 61,020 视觉中心 (727,581)，墨迹高约88 => fs 112
    paste_digits(b, '61,020', 112, cx=727, cy=581)
    vals = ['61,020', '30,510', '12,204', '6,102', '3,051', '3,051']
    rights = [489, 989, 489, 989, 489, 989]
    centers = [831, 831, 940, 940, 1050, 1050]
    for i, v in enumerate(vals):
        paste_digits(b, v, 46, right=rights[i], cy=centers[i])
    return b


def page1():
    b = make_base(1)
    b.alpha_composite(load('jp_hero_current.png'), (52, 398))
    b.alpha_composite(load('jp_section_current.png'), (115, 695))
    b.alpha_composite(load('jp_table_bg_current.png'), (50, 790))
    for i in range(5):
        row = load('jp_row_bg.png')
        cy = 891.5 + i * 71
        b.alpha_composite(row, (int(545 - row.width / 2), int(cy - row.height / 2)))
        hand = load('jp_hand_%d.png' % i)
        b.alpha_composite(hand, (124, [869, 940, 1011, 1082, 1153][i]))
    for i, v in enumerate(['20%', '10%', '10%', '2%', '2%']):
        paste_digits(b, v, 34, right=948, cy=896 + i * 71)
    b.alpha_composite(load('jp_rule_current.png'), (52, 1218))
    paste_digits(b, '30,020', 91, cx=695, cy=607)
    draw_text(b, '底皮 20/40', PING, 27, cx=690, cy=535, fill=(247, 208, 120, 255))
    return b


def page2():
    b = make_base(2)
    b.alpha_composite(load('jp_hero_record.png'), (52, 424))
    b.alpha_composite(load('jp_no_winner.png'), (366, 545))
    draw_text(b, '—', PING, 30, cx=448, cy=647, fill=(240, 220, 180, 255))
    b.alpha_composite(load('jp_section_record.png'), (115, 728))
    b.alpha_composite(load('jp_record_table_bg.png'), (50, 792))
    b.alpha_composite(load('jp_record_empty.png'), (220, 955))
    return b


if __name__ == '__main__':
    for i, fn in enumerate([page0, page1, page2]):
        img = fn().convert('RGB')
        img.save(os.path.join(PREV, '预览-%d.png' % i))
        img.save('/tmp/jp_preview_%d.png' % i)
    print('preview done, ink bbox', INK_TOP, INK_BOT)
