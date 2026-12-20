# -*- coding: utf-8 -*-
"""排行榜 V13 三榜切换按钮：与 1皮/2皮 胶囊同高度视觉（胶囊体 54 高，节点 180×76），黑红霓虹/暗金玻璃 6 张烘焙切图。"""
import os, json, uuid
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/12-排行榜")
OUT = os.path.join(ROOT, "assets/V10/12-排行榜/rank")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
IDS_FILE = os.path.join(SRC, "rank_ids_v13.json")
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261216aa01")

W, H = 204, 76          # 逻辑尺寸（节点同尺寸）
SS = 4                  # 4x 超采样后缩到 2x 输出
OW, OH = W * 2, H * 2   # 408×152

def det_uuid(name, kind):
    return str(uuid.uuid5(NS, "v10-rank-v13/%s/%s" % (kind, name)))

def write_meta(name, w, h):
    info = {"uuid": det_uuid(name, "tex"), "sf": det_uuid(name, "sf"), "w": w, "h": h, "border": [0, 0, 0, 0]}
    meta = {"ver": "2.3.7", "uuid": info["uuid"], "importer": "texture", "type": "sprite",
            "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
            "genMipmaps": False, "packable": False, "width": w, "height": h, "platformSettings": {},
            "subMetas": {name: {"ver": "1.0.6", "uuid": info["sf"], "importer": "sprite-frame",
                                "rawTextureUuid": info["uuid"], "trimType": "none", "trimThreshold": 1,
                                "rotated": False, "offsetX": 0, "offsetY": 0, "trimX": 0, "trimY": 0,
                                "width": w, "height": h, "rawWidth": w, "rawHeight": h,
                                "borderTop": 0, "borderBottom": 0, "borderLeft": 0, "borderRight": 0,
                                "subMetas": {}}}}
    json.dump(meta, open(os.path.join(OUT, name + ".png.meta"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return info

def vgrad(w, h, top, mid, bot):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); px = im.load()
    for y in range(h):
        t = y / max(1, h - 1)
        if t < 0.5: u = t / 0.5; a, b = top, mid
        else: u = (t - 0.5) / 0.5; a, b = mid, bot
        px_row = tuple(int(round(a[i] + (b[i] - a[i]) * u)) for i in range(4))
        for x in range(w): px[x, y] = px_row
    return im

def draw_button(text, on):
    s = SS
    w, h = W * s, H * s
    # 胶囊体（与 rank_tier 胶囊一致：左右 16、上下 11 留空 → 148×54 视觉胶囊）
    x0, y0, x1, y1 = 16 * s, 11 * s, (W - 16) * s, (H - 11) * s
    rad = (y1 - y0) // 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    # --- 外发光（先在独立层画，再垫底） ---
    if on:
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
        gd.rounded_rectangle((x0 - 1 * s, y0 - 1 * s, x1 + 1 * s, y1 + 1 * s), radius=rad + s,
                             outline=(255, 46, 40, 170), width=int(2.6 * s))
        glow = glow.filter(ImageFilter.GaussianBlur(3.0 * s))
        im = Image.alpha_composite(im, glow)
    else:
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
        gd.rounded_rectangle((x0, y0, x1, y1), radius=rad, outline=(88, 66, 48, 150), width=int(1.8 * s))
        glow = glow.filter(ImageFilter.GaussianBlur(2.2 * s))
        im = Image.alpha_composite(im, glow)
    # --- 胶囊主体渐变 ---
    body = vgrad(w, h,
                 (96, 18, 25, 255) if on else (40, 37, 39, 255),
                 (42, 7, 11, 255) if on else (17, 16, 17, 255),
                 (24, 4, 6, 255) if on else (7, 7, 8, 255))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((x0, y0, x1, y1), radius=rad, fill=255)
    im.paste(body, (0, 0), mask)
    d = ImageDraw.Draw(im)
    # --- 内发光 / 玻璃倒角 ---
    inner = Image.new("RGBA", (w, h), (0, 0, 0, 0)); idr = ImageDraw.Draw(inner)
    if on:
        # 顶部红白高光 + 底部红色内反光（rank_tier1_on 风格）
        idr.rounded_rectangle((x0 + int(4.5 * s), y0 + int(2.2 * s), x1 - int(4.5 * s), y0 + int(8.5 * s)),
                              radius=int(7 * s), fill=(255, 176, 156, 58))
        idr.rounded_rectangle((x0 + int(3.5 * s), y1 - int(7.5 * s), x1 - int(3.5 * s), y1 - int(2.0 * s)),
                              radius=int(7 * s), fill=(255, 58, 44, 72))
    else:
        # 黑玻璃顶高光 + 淡暖灰底缘（rank_tier5_off 风格）
        idr.rounded_rectangle((x0 + int(5 * s), y0 + int(2.0 * s), x1 - int(5 * s), y0 + int(8.0 * s)),
                              radius=int(7 * s), fill=(230, 220, 214, 30))
        idr.rounded_rectangle((x0 + int(3.5 * s), y1 - int(7.0 * s), x1 - int(3.5 * s), y1 - int(2.0 * s)),
                              radius=int(7 * s), fill=(190, 160, 130, 26))
    inner = inner.filter(ImageFilter.GaussianBlur(1.4 * s))
    inner_c = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    im = Image.alpha_composite(im, Image.composite(inner, inner_c, mask))
    d = ImageDraw.Draw(im)
    # --- 边框 ---
    if on:
        d.rounded_rectangle((x0, y0, x1, y1), radius=rad, outline=(255, 86, 78, 255), width=int(2.4 * s))
        d.rounded_rectangle((x0 + int(2.4 * s), y0 + int(2.4 * s), x1 - int(2.4 * s), y1 - int(2.4 * s)),
                            radius=rad - int(2.4 * s), outline=(255, 170, 150, 95), width=int(1.0 * s))
    else:
        d.rounded_rectangle((x0, y0, x1, y1), radius=rad, outline=(158, 148, 138, 235), width=int(1.8 * s))
        d.rounded_rectangle((x0 + int(2.0 * s), y0 + int(2.0 * s), x1 - int(2.0 * s), y1 - int(2.0 * s)),
                            radius=rad - int(2.0 * s), outline=(255, 236, 214, 26), width=int(1.0 * s))
    # --- 文字：与 1皮/2皮 胶囊一致的字重与字号（fs29） ---
    font = ImageFont.truetype(FONT, int(29 * s))
    cy = (y0 + y1) // 2
    if on:
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).text((w // 2, cy + int(0.6 * s)), text, font=font, fill=(90, 8, 10, 200),
                                    anchor="mm", stroke_width=int(1.2 * s), stroke_fill=(90, 8, 10, 200))
        shadow = shadow.filter(ImageFilter.GaussianBlur(1.1 * s))
        im = Image.alpha_composite(im, Image.composite(shadow, Image.new("RGBA", (w, h), (0, 0, 0, 0)), mask))
        d = ImageDraw.Draw(im)
        d.text((w // 2, cy), text, font=font, fill=(255, 247, 240, 255), anchor="mm",
               stroke_width=int(0.7 * s), stroke_fill=(255, 240, 232, 255))
    else:
        d.text((w // 2, cy + int(0.6 * s)), text, font=font, fill=(20, 12, 6, 170), anchor="mm",
               stroke_width=int(0.7 * s), stroke_fill=(20, 12, 6, 170))
        d.text((w // 2, cy), text, font=font, fill=(233, 201, 143, 255), anchor="mm",
               stroke_width=int(0.5 * s), stroke_fill=(233, 201, 143, 255))
    return im.resize((OW, OH), Image.LANCZOS)

def main():
    tabs = [("hand", "玩家手数榜"), ("score", "玩家赢分榜"), ("proxy", "代理红利榜")]
    ids = json.load(open(IDS_FILE, encoding="utf-8")) if os.path.exists(IDS_FILE) else {"ids": {}}
    for key, text in tabs:
        for state, on in (("on", True), ("off", False)):
            name = "rank_tab_%s_%s" % (key, state)
            draw_button(text, on).save(os.path.join(OUT, name + ".png"))
            ids["ids"][name] = write_meta(name, OW, OH)
            print(name, ids["ids"][name]["sf"])
    json.dump(ids, open(IDS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
