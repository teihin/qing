#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成「我的成员」6 种角色胶囊底图（含菱形标记与外发光，2x 透明 PNG + .meta）。"""
from pathlib import Path
import json, uuid
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path('/Volumes/SSD/qing')
OUT = ROOT / 'assets/V10/80-成员角色牌V41'
OUT.mkdir(parents=True, exist_ok=True)
MAP_PATH = Path('/tmp/roles/role_badge_assets.json')

ROLES = [
    dict(role='大盟主', key='bigboss', w=94,
         text=(255, 230, 160), border=(242, 190, 82), top=(104, 67, 16), bot=(34, 20, 8), glow=(255, 204, 84)),
    dict(role='盟主', key='leader', w=60,
         text=(255, 168, 200), border=(240, 92, 154), top=(102, 27, 57), bot=(34, 11, 21), glow=(255, 95, 150)),
    dict(role='群主', key='owner', w=60,
         text=(255, 190, 136), border=(248, 136, 66), top=(104, 50, 18), bot=(34, 18, 10), glow=(255, 145, 70)),
    dict(role='管理员', key='admin', w=78,
         text=(222, 198, 255), border=(174, 130, 250), top=(64, 41, 109), bot=(22, 15, 36), glow=(170, 120, 255)),
    dict(role='合伙人', key='partner', w=78,
         text=(158, 243, 250), border=(68, 208, 226), top=(18, 75, 87), bot=(9, 24, 31), glow=(70, 220, 235)),
    dict(role='玩家', key='player', w=60,
         text=(230, 235, 242), border=(142, 156, 174), top=(64, 70, 82), bot=(24, 27, 32), glow=(150, 165, 185)),
]

S = 2          # 2x 贴图
PAD = 8 * S    # 外发光留边
BODY_H = 26 * S

def render_badge(st):
    w = st['w'] * S
    W = st['w'] * S + PAD * 2
    H = BODY_H + PAD * 2
    mask = Image.new('L', (w, BODY_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, BODY_H - 1), radius=BODY_H / 2.0, fill=255)

    # 外发光
    glow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle((PAD, PAD, PAD + w - 1, PAD + BODY_H - 1),
                                           radius=BODY_H / 2.0, fill=st['glow'] + (140,))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=4.5))

    # 胶囊纵向渐变
    grad = Image.new('RGBA', (w, BODY_H), (0, 0, 0, 0))
    gpx = grad.load()
    for y in range(BODY_H):
        t = y / max(1, BODY_H - 1)
        c = tuple(int(round(st['top'][i] * (1 - t) + st['bot'][i] * t)) for i in range(3)) + (250,)
        for x in range(w):
            gpx[x, y] = c
    grad.putalpha(mask)

    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    out.alpha_composite(glow, (0, 0))
    out.alpha_composite(grad, (PAD, PAD))
    d = ImageDraw.Draw(out)
    d.rounded_rectangle((PAD, PAD, PAD + w - 1, PAD + BODY_H - 1),
                        radius=BODY_H / 2.0, outline=st['border'] + (245,), width=2)
    d.arc((PAD + 4, PAD + 1, PAD + w - 4, PAD + BODY_H - 1), 200, 340,
          fill=(255, 255, 255, 55), width=1)

    # 左侧小菱形
    cx = PAD + 8 * S + 5 * S / 2.0
    cy = PAD + BODY_H / 2.0
    r = 5 * S * 0.40
    d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=st['text'] + (255,))
    return out


def make_meta(file_base, tex_uuid, sf_uuid, w, h):
    return {
        "ver": "2.3.7",
        "uuid": tex_uuid,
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
            file_base: {
                "ver": "1.0.6",
                "uuid": sf_uuid,
                "importer": "sprite-frame",
                "rawTextureUuid": tex_uuid,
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
                "borderTop": 0,
                "borderBottom": 0,
                "borderLeft": 0,
                "borderRight": 0,
                "subMetas": {}
            }
        }
    }


if __name__ == '__main__':
    folder_meta = OUT.parent / (OUT.name + '.meta')
    if not folder_meta.exists():
        folder_meta.write_text(json.dumps({
            "ver": "1.1.3", "uuid": str(uuid.uuid4()), "importer": "folder",
            "isBundle": False, "bundleName": "", "priority": 1,
            "compressionType": {}, "optimizeHotUpdate": {}, "inlineSpriteFrames": {},
            "isRemoteBundle": {}, "subMetas": {}
        }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    mapping = {}
    for st in ROLES:
        base = 'role_pill_' + st['key']
        img = render_badge(st)
        png = OUT / (base + '.png')
        img.save(png)
        meta_path = OUT / (base + '.png.meta')
        if meta_path.exists():
            m = json.loads(meta_path.read_text(encoding='utf-8'))
        else:
            m = make_meta(base, str(uuid.uuid4()), str(uuid.uuid4()), img.width, img.height)
            meta_path.write_text(json.dumps(m, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        sf_uuid = m['subMetas'][base]['uuid']
        mapping[st['role']] = dict(
            key=st['key'], file=png.as_posix(), width=st['w'], node_w=st['w'] + 16, node_h=42,
            texture_w=img.width, texture_h=img.height, spriteframe=sf_uuid,
            color=[st['text'][0] / 255.0, st['text'][1] / 255.0, st['text'][2] / 255.0],
            label_w=st['w'] - 26,
        )
        print(st['role'], base, img.size, sf_uuid)
    MAP_PATH.write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding='utf-8')