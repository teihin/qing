# -*- coding: utf-8 -*-
"""牌型提示 V10 效果图合成：只替换弹窗底板与标题牌，2.png 牌面/文字原样保留。"""
import os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = "/Volumes/SSD/qing"
PANEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hand_panel.png")
TITLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hand_title.png")
CONTENT = os.path.join(ROOT, "assets/imagesKK/公用/2.png")
OUT = os.path.join(ROOT, "design-previews/效果图V10-new/14-牌型提示/01-牌型提示.png")
W, H = 750, 1624

def make_bg():
    """深酒红黑桌面氛围背景（仅效果图展示底，不属于弹窗切图）。"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
    base = np.zeros((H, W, 3), dtype=np.float64)
    base[..., 0] = 10 + 12 * np.exp(-(((xx - W/2)/380)**2 + ((yy - H/2)/640)**2))
    base[..., 1] = 4 + 3 * np.exp(-(((xx - W/2)/380)**2 + ((yy - H/2)/640)**2))
    base[..., 2] = 7 + 5 * np.exp(-(((xx - W/2)/380)**2 + ((yy - H/2)/640)**2))
    # 顶部/底部暖红氛围光
    topg = np.exp(-(((xx - W/2)/330)**2 + ((yy - 60)/260)**2))
    botg = np.exp(-(((xx - W/2)/360)**2 + ((yy - H + 40)/260)**2))
    base[..., 0] += topg*38 + botg*30
    base[..., 1] += topg*8 + botg*6
    base[..., 2] += topg*9 + botg*7
    rng = np.random.default_rng(1216)
    base += rng.normal(0, 1.2, (H, W, 1))
    im = Image.fromarray(np.clip(base,0,255).astype(np.uint8), "RGB").convert("RGBA")
    # 柔焦金色光斑
    glow = Image.new("RGBA", (W, H), (0,0,0,0))
    d = ImageDraw.Draw(glow)
    random.seed(12)
    for _ in range(38):
        x = random.choice([random.randint(-20,120), random.randint(W-120,W+20), random.randint(0,W)])
        y = random.choice([random.randint(0,220), random.randint(H-240,H), random.randint(0,H)])
        r = random.randint(2, 10)
        a = random.randint(18, 65)
        d.ellipse((x-r,y-r,x+r,y+r), fill=(255,196,120,a))
    glow = glow.filter(ImageFilter.GaussianBlur(6))
    im.alpha_composite(glow)
    return im

def make_title_text(width, height, text="牌型展示", font_size=36):
    S = 4
    w, h = width*S, height*S
    layer = Image.new("RGBA", (w, h), (0,0,0,0))
    font_path = "/System/Library/Fonts/Hiragino Sans GB.ttc"
    font = ImageFont.truetype(font_path, font_size*S, index=1)
    # 字间距排版
    spacing = 3 * S
    widths = [font.getbbox(ch)[2]-font.getbbox(ch)[0] for ch in text]
    total = sum(widths) + spacing*(len(text)-1)
    x = (w - total) // 2
    # 阴影
    shadow = Image.new("RGBA", (w, h), (0,0,0,0))
    sd = ImageDraw.Draw(shadow)
    cx = x
    for ch, cw in zip(text, widths):
        sd.text((cx, h//2), ch, font=font, fill=(0,0,0,190), anchor="lm", stroke_width=2*S, stroke_fill=(0,0,0,160))
        cx += cw + spacing
    shadow = shadow.filter(ImageFilter.GaussianBlur(2.4*S))
    layer.alpha_composite(shadow, (0, 3*S))
    # 渐变文字
    grad = Image.new("RGBA", (w, h), (0,0,0,0))
    gd = ImageDraw.Draw(grad)
    cx = x
    for ch, cw in zip(text, widths):
        gd.text((cx, h//2), ch, font=font, fill=(255,255,255,255), anchor="lm")
        cx += cw + spacing
    # 竖向暖金渐变
    arr = np.array(grad)
    alpha = arr[...,3]
    ys = np.linspace(0, 1, h).reshape(h,1)
    top = np.array([255, 244, 214]); bot = np.array([236, 180, 104])
    color = (top[None,None,:]*(1-ys[...,None]) + bot[None,None,:]*ys[...,None]).astype(np.uint8)
    arr[...,:3] = color
    arr[...,3] = alpha
    layer.alpha_composite(Image.fromarray(arr, "RGBA"))
    # 描边：暗棕金
    stroke = Image.new("RGBA", (w, h), (0,0,0,0))
    st = ImageDraw.Draw(stroke)
    cx = x
    for ch, cw in zip(text, widths):
        st.text((cx, h//2), ch, font=font, fill=None, anchor="lm", stroke_width=1*S, stroke_fill=(86, 38, 16, 210))
        cx += cw + spacing
    # 把描边垫在文字下面
    out = Image.new("RGBA", (w, h), (0,0,0,0))
    out.alpha_composite(stroke)
    out.alpha_composite(layer)
    return out.resize((width, height), Image.LANCZOS)

def main():
    bg = make_bg()
    panel = Image.open(PANEL).convert("RGBA").resize((620, 1240), Image.LANCZOS)
    px, py = 65, 192
    bg.alpha_composite(panel, (px, py))

    # 标题牌：相对面板 top+36，350x76，居中
    plaque = Image.open(TITLE).convert("RGBA").resize((350, 76), Image.LANCZOS)
    tx, ty = 375 - 175, py + 36
    bg.alpha_composite(plaque, (tx, ty))
    txt = make_title_text(350, 76, "牌型展示", 36)
    bg.alpha_composite(txt, (tx, ty))

    # 原 2.png：503x1080，宽度铺满，内容与标题牌下沿对齐（panel top+112）
    content = Image.open(CONTENT).convert("RGBA").resize((503, 1080), Image.LANCZOS)
    cx = 375 - 503/2
    cy = py + 112
    bg.alpha_composite(content, (int(round(cx)), cy))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    bg.convert("RGB").save(OUT, quality=95)
    print("saved", OUT)

if __name__ == "__main__":
    main()
