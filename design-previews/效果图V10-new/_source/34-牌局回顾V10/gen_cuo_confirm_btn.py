# -*- coding: utf-8 -*-
"""搓牌窗口「看牌/确定」按钮 V13 新美术：黑玻璃+暗金描边+底部红霓虹内光+金白文字，295×85@2x=590×170，替换旧 imagesKK/公用/确定.png。"""
import os, json, uuid
from PIL import Image, ImageDraw, ImageFont, ImageFilter
ROOT = "/Volumes/SSD/qing"
OUT = os.path.join(ROOT, "assets/V10/20-牌局回顾与文字牌谱")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261216aa01")
W, H, SS = 295, 85, 4
OW, OH = W * 2, H * 2

def vgrad(w, h, stops):
    im = Image.new("RGBA", (w, h)); px = im.load()
    for y in range(h):
        t = y / max(1, h - 1)
        for i in range(len(stops) - 1):
            t0, c0 = stops[i]; t1, c1 = stops[i + 1]
            if t0 <= t <= t1 or (i == len(stops) - 2 and t > t1):
                u = 0 if t1 == t0 else max(0, min(1, (t - t0) / (t1 - t0)))
                col = tuple(int(round(c0[k] + (c1[k] - c0[k]) * u)) for k in range(4))
                for x in range(w): px[x, y] = col
                break
    return im

def draw():
    s = SS; w, h = W * s, H * s
    x0, y0, x1, y1 = int(45 * s), int(13 * s), int(250 * s), int(72 * s)
    rad = (y1 - y0) // 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    # 外发光：顶部暖金微光 + 底部红霓虹
    gl = Image.new("RGBA", (w, h), (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
    gd.rounded_rectangle((x0 - s, y0 - s, x1 + s, y1 + s), radius=rad + s, outline=(214, 150, 78, 110), width=int(2.6 * s))
    gd.rounded_rectangle((x0 + int(10 * s), y1 - int(4 * s), x1 - int(10 * s), y1 + int(2 * s)), radius=int(3 * s), fill=(255, 52, 42, 150))
    gl = gl.filter(ImageFilter.GaussianBlur(3.0 * s))
    im = Image.alpha_composite(im, gl)
    # 主体黑玻璃渐变
    body = vgrad(w, h, [(0.0, (58, 46, 38, 255)), (0.35, (28, 22, 19, 255)), (0.75, (13, 10, 10, 255)), (1.0, (34, 8, 10, 255))])
    mask = Image.new("L", (w, h), 0); ImageDraw.Draw(mask).rounded_rectangle((x0, y0, x1, y1), radius=rad, fill=255)
    im.paste(body, (0, 0), mask)
    # 内高光与底部红光
    inner = Image.new("RGBA", (w, h), (0, 0, 0, 0)); idr = ImageDraw.Draw(inner)
    idr.rounded_rectangle((x0 + int(5 * s), y0 + int(2.4 * s), x1 - int(5 * s), y0 + int(17 * s)), radius=int(14 * s), fill=(255, 226, 186, 30))
    idr.rounded_rectangle((x0 + int(12 * s), y1 - int(12 * s), x1 - int(12 * s), y1 - int(2.5 * s)), radius=int(8 * s), fill=(255, 48, 38, 90))
    inner = inner.filter(ImageFilter.GaussianBlur(2.4 * s))
    im = Image.alpha_composite(im, Image.composite(inner, Image.new("RGBA", (w, h), (0, 0, 0, 0)), mask))
    d = ImageDraw.Draw(im)
    # 双层暗金描边（外层亮金、内层暗金）
    d.rounded_rectangle((x0, y0, x1, y1), radius=rad, outline=(198, 150, 92, 255), width=int(2.4 * s))
    d.rounded_rectangle((x0 + int(2.6 * s), y0 + int(2.6 * s), x1 - int(2.6 * s), y1 - int(2.6 * s)), radius=rad - int(2.6 * s), outline=(92, 66, 40, 230), width=int(1.1 * s))
    # 底部红色霓虹线（贴内底，中间亮两边淡）
    line = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ld = ImageDraw.Draw(line)
    ld.rounded_rectangle((x0 + int(26 * s), y1 - int(4.2 * s), x1 - int(26 * s), y1 - int(2.4 * s)), radius=int(1.5 * s), fill=(255, 86, 66, 230))
    line = line.filter(ImageFilter.GaussianBlur(1.2 * s))
    im = Image.alpha_composite(im, Image.composite(line, Image.new("RGBA", (w, h), (0, 0, 0, 0)), mask))
    d = ImageDraw.Draw(im)
    # 文字「确定」：金白渐变感，中心亮
    font = ImageFont.truetype(FONT, int(32 * s))
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    d.text((cx, cy + int(1.0 * s)), "确定", font=font, fill=(0, 0, 0, 180), anchor="mm", stroke_width=int(1.0 * s), stroke_fill=(0, 0, 0, 180))
    d.text((cx, cy), "确定", font=font, fill=(246, 220, 170, 255), anchor="mm", stroke_width=int(1.0 * s), stroke_fill=(246, 220, 170, 255))
    d.text((cx, cy - int(0.4 * s)), "确定", font=font, fill=(255, 244, 224, 255), anchor="mm", stroke_width=int(0.5 * s), stroke_fill=(255, 244, 224, 255))
    return im.resize((OW, OH), Image.LANCZOS)

def main():
    name = "cuo_confirm_btn_v13"
    im = draw(); im.save(os.path.join(OUT, name + ".png"))
    tex = str(uuid.uuid5(NS, "v10-cuo-confirm/tex"))
    sf = str(uuid.uuid5(NS, "v10-cuo-confirm/sf"))
    meta = {"ver": "2.3.7", "uuid": tex, "importer": "texture", "type": "sprite", "wrapMode": "clamp",
            "filterMode": "bilinear", "premultiplyAlpha": False, "genMipmaps": False, "packable": False,
            "width": OW, "height": OH, "platformSettings": {},
            "subMetas": {name: {"ver": "1.0.6", "uuid": sf, "importer": "sprite-frame", "rawTextureUuid": tex,
                                "trimType": "none", "trimThreshold": 1, "rotated": False, "offsetX": 0, "offsetY": 0,
                                "trimX": 0, "trimY": 0, "width": OW, "height": OH, "rawWidth": OW, "rawHeight": OH,
                                "borderTop": 0, "borderBottom": 0, "borderLeft": 0, "borderRight": 0, "subMetas": {}}}}
    json.dump(meta, open(os.path.join(OUT, name + ".png.meta"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    info = {"tex": tex, "sf": sf}
    json.dump(info, open(os.path.join(ROOT, "design-previews/效果图V10-new/_source/34-牌局回顾V10/cuo_confirm_btn_ids.json"), "w"), indent=2)
    print(info)

if __name__ == "__main__":
    main()
