# -*- coding: utf-8 -*-
"""逃跑惩罚统计 V10 切图生成（assets/V10/04-我的/escapestat/）。"""
import json, os, uuid
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = '/Volumes/SSD/qing/assets/V10/04-我的/escapestat'
META_PLAIN = '/Volumes/SSD/qing/assets/V10/04-我的/quotagrant/t_qg_head.png.meta'
FONT = '/Volumes/SSD/qing/assets/font/PingFF.ttf'
os.makedirs(OUT, exist_ok=True)

GOLD_HI = (255, 240, 200); GOLD_MID = (232, 200, 138); GOLD_LO = (186, 141, 79)


def font(sz):
    return ImageFont.truetype(FONT, sz)


def gold_text(text, size, tracking=0, hi=GOLD_HI, mid=GOLD_MID, lo=GOLD_LO,
              outline=(46, 14, 8, 210)):
    f = font(size)
    tmp = Image.new('L', (10, 10))
    d = ImageDraw.Draw(tmp)
    widths = [d.textlength(ch, font=f) for ch in text]
    tw = int(sum(widths) + tracking * (len(text) - 1)) + size
    asc, desc = f.getmetrics()
    im = Image.new('L', (tw, asc + desc + 8), 0)
    dd = ImageDraw.Draw(im)
    x = size // 2
    for ch, cw in zip(text, widths):
        dd.text((x, 4), ch, font=f, fill=255)
        x += cw + tracking
    bb = im.getbbox()
    im = im.crop(bb)
    w, h = im.size
    grad = np.linspace(0, 1, h).reshape(h, 1)
    rgba = np.zeros((h, w, 4))
    for i in range(3):
        rgba[:, :, i] = (np.array(hi[i]) * (1 - grad) + np.array(lo[i]) * grad)
    rgba[:, :, 3] = np.array(im)
    out = Image.fromarray(rgba.astype(np.uint8), 'RGBA')
    m = im.filter(ImageFilter.MaxFilter(3))
    stroke = Image.new('RGBA', (w, h), outline)
    stroke.putalpha(m.point(lambda v: int(v * 0.85)))
    top = Image.new('L', (w, h), 0)
    top.paste(im, (0, max(1, h // 40)))
    hi_mask = Image.fromarray(np.clip(np.array(im, np.int16) - np.array(top, np.int16), 0, 255).astype(np.uint8))
    glow = Image.new('RGBA', (w, h), (255, 246, 214, 255))
    glow.putalpha(hi_mask.point(lambda v: int(v * 0.55)))
    body = Image.alpha_composite(out, glow)
    res = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    res.alpha_composite(stroke, (0, 0))
    res.alpha_composite(body, (0, 0))
    return res


def write_meta(png_path, name):
    tmpl = json.load(open(META_PLAIN, encoding='utf-8'))
    im = Image.open(png_path)
    w, h = im.size
    raw = str(uuid.uuid4())
    sf = str(uuid.uuid4())
    tmpl['uuid'] = raw
    tmpl['width'] = w
    tmpl['height'] = h
    sub = tmpl['subMetas']
    key = list(sub.keys())[0]
    s = sub.pop(key)
    s['uuid'] = sf
    s['rawTextureUuid'] = raw
    s['width'] = w
    s['height'] = h
    s['rawWidth'] = w
    s['rawHeight'] = h
    tmpl['subMetas'] = {name: s}
    with open(png_path + '.meta', 'w', encoding='utf-8') as f:
        json.dump(tmpl, f, ensure_ascii=False, indent=2)
    return sf


ids = {}

# 标题「逃跑惩罚统计」
t = gold_text('逃跑惩罚统计', 46, tracking=3)
pad = 4
c = Image.new('RGBA', (t.width + pad * 2, t.height + pad * 2), (0, 0, 0, 0))
c.alpha_composite(t, (pad, pad))
p = os.path.join(OUT, 't_ep_title.png'); c.save(p)
ids['t_ep_title'] = {'uuid': write_meta(p, 't_ep_title'), 'w': c.width, 'h': c.height}

# 表头 698x64：时间/玩家/扣款/分盟/牌桌 + 四条竖线
HW, HH = 698, 64
head = Image.new('RGBA', (HW, HH), (0, 0, 0, 0))
for cx, txt in ((55, '时间'), (186, '玩家'), (333, '扣款'), (478, '分盟'), (625, '牌桌')):
    gt = gold_text(txt, 28, tracking=0)
    head.alpha_composite(gt, (int(round(cx - gt.width / 2)), int(round(31 - gt.height / 2))))
d = ImageDraw.Draw(head)
for cx in (110, 262, 404, 552):
    d.line([(cx, 17), (cx, 47)], fill=(206, 162, 96, 230), width=1)
p = os.path.join(OUT, 't_ep_head.png'); head.save(p)
ids['t_ep_head'] = {'uuid': write_meta(p, 't_ep_head'), 'w': HW, 'h': HH}

# 行内竖分隔（半透明金线 1x112）
for nm, a in (('ep_sep', 150), ('ep_cardsep', 105)):
    im = Image.new('RGBA', (1, 112), (206, 162, 96, a))
    p = os.path.join(OUT, nm + '.png'); im.save(p)
    ids[nm] = {'uuid': write_meta(p, nm), 'w': 1, 'h': 112}

json.dump(ids, open('/tmp/ep/ids.json', 'w'), indent=1)
print(json.dumps(ids, indent=1))