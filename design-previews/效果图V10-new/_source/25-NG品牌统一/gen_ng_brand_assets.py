#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成与安卓/iOS 应用图标一致的 NG 品牌切图。

母版：build-templates/jsb-link/frameworks/runtime-src/proj.ios_mac/ios/Images.xcassets/AppIcon.appiconset/Icon-1024.png
输出（默认覆盖正式资源，保持原尺寸与 UUID）：
  assets/V10/01-登录界面/login_logo.png          400x560  登录/更新界面主图标（方图标居中）
  assets/V10/01-登录界面/register_brand.png      600x96   注册/重置弹窗横向品牌
  assets/V10/02-大厅/lobby_brand.png             184x184  大厅顶部应用图标（统一完整图标，节点 92x92）
  assets/V10/02-大厅/lobby_nav_center.png        216x216  大厅底部导航中间图标
  assets/V10/07-弹窗/settings/st_logo.png        226x238  系统设置/密码弹窗品牌
"""
import os, sys, base64, io, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
MASTER = os.path.join(ROOT, "build-templates/jsb-link/frameworks/runtime-src/proj.ios_mac/ios/Images.xcassets/AppIcon.appiconset/Icon-1024.png")
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_REG = "/System/Library/Fonts/Supplemental/Arial.ttf"

# 母版中的区域（1024 基准）
EMBLEM_BOX = (146, 208, 878, 586)   # NG 红色徽标（含黑色底）
POKER_BOX  = (146, 694, 878, 862)   # 白色 POKER 字

SS = 4  # 圆角超采样


def load_master():
    return Image.open(MASTER).convert("RGB")


def rounded_mask(size, radius):
    w, h = size
    big = Image.new("L", (w * SS, h * SS), 0)
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=radius * SS, fill=255)
    return big.resize((w, h), Image.LANCZOS)


def add_rim(img, radius, alpha=26, width=1.2):
    """在圆角内沿加一圈很淡的亮边，让纯黑图标在近黑背景上仍有清晰轮廓。"""
    w, h = img.size
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    inset = int(width * SS * 1.6)
    d.rounded_rectangle([inset, inset, w * SS - 1 - inset, h * SS - 1 - inset],
                        radius=max(1, int(radius * SS - inset)), outline=(255, 255, 255, alpha), width=max(1, int(width * SS)))
    rim = big.resize((w, h), Image.LANCZOS)
    out = Image.alpha_composite(img, rim)
    return out


def make_icon(size):
    """完整应用图标（黑圆角底 + 红色 NG 徽标 + 白色 POKER），透明圆角外。"""
    m = load_master()
    ic = m.resize((size, size), Image.LANCZOS).convert("RGBA")
    radius = int(round(size * 210 / 1024))
    mask = rounded_mask((size, size), radius)
    ic.putalpha(mask)
    return add_rim(ic, radius, alpha=24, width=max(0.8, size / 300.0))


def make_dark_tile(size, radius_ratio=210/1024):
    """黑圆角底（轻微纵向渐变，贴近母版图标），带透明圆角。"""
    w = size
    h = size
    top = np.array([12, 12, 13], dtype=np.float32)
    bot = np.array([1, 1, 1], dtype=np.float32)
    t = np.linspace(0, 1, h)[:, None]
    grad = (top[None, :] * (1 - t) + bot[None, :] * t).astype(np.uint8)
    arr = np.repeat(grad[:, None, :], w, axis=1)
    tile = Image.fromarray(arr, "RGB").convert("RGBA")
    radius = int(round(size * radius_ratio))
    tile.putalpha(rounded_mask((w, h), radius))
    return add_rim(tile, radius, alpha=30, width=max(1.0, size / 120.0))


def emblem_layer(master, target_w):
    """从母版裁出 NG 徽标，黑色底用最大混合自然融入黑底。"""
    crop = master.crop(EMBLEM_BOX)
    r = target_w / crop.width
    tw, th = int(round(crop.width * r)), int(round(crop.height * r))
    return crop.resize((tw, th), Image.LANCZOS)


def paste_emblem(tile_rgba, master, center=None, width_ratio=0.72, y_ratio=None):
    w, h = tile_rgba.size
    em = emblem_layer(master, int(round(w * width_ratio)))
    ew, eh = em.size
    cx = w // 2 if center is None else center[0]
    cy = h // 2 if center is None else center[1]
    x0 = int(round(cx - ew / 2))
    y0 = int(round(cy - eh / 2))
    base = np.array(tile_rgba, dtype=np.uint8)
    # 只保留 tile 的 RGB，max 混合到 RGB 通道（保持圆角 alpha）
    reg = base[y0:y0 + eh, x0:x0 + ew, :3]
    src = np.array(em, dtype=np.uint8)
    reg[:] = np.maximum(reg, src)
    base[y0:y0 + eh, x0:x0 + ew, :3] = reg
    return Image.fromarray(base, "RGBA")


def poker_alpha(master, target_w):
    """提取母版中的白色 POKER 字为 alpha 图层。"""
    crop = master.crop(POKER_BOX)
    a = np.array(crop).max(axis=2).astype(np.float32)
    alpha = np.clip((a - 6.0) * 255.0 / (248.0 - 6.0), 0, 255).astype(np.uint8)
    mask = Image.fromarray(alpha, "L").resize(
        (target_w, int(round(target_w * crop.height / crop.width))), Image.LANCZOS)
    return mask


def paste_poker(canvas, master, target_w, left, top, color=(255, 255, 255)):
    mask = poker_alpha(master, target_w)
    layer = Image.new("RGBA", mask.size, color + (0,))
    layer.putalpha(mask)
    canvas.alpha_composite(layer, (left, top))
    return mask.size


def draw_tracked_text(draw, xy, text, font, fill, tracking=0):
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill)
        x += draw.textlength(ch, font=font) + tracking


def build_login_logo(master):
    # 400x560：方图标 400x400 垂直居中（外层透明留白，保持 prefab 节点 200x280 / Widget 位置不变）
    c = Image.new("RGBA", (400, 560), (0, 0, 0, 0))
    c.alpha_composite(make_icon(400), (0, 80))
    return c


def build_st_logo(master):
    # 226x238：方图标 226x226 垂直居中
    c = Image.new("RGBA", (226, 238), (0, 0, 0, 0))
    c.alpha_composite(make_icon(226), (0, 6))
    return c


def build_nav_center(master):
    return make_icon(216)


def build_lobby_brand(master):
    # 184x184：大厅顶部统一使用完整应用图标（黑圆角底 + 红色 NG 徽标 + 白色 POKER），放大显示为 92x92
    return make_icon(184)


def build_register_brand(master):
    # 600x96：黑圆角图标 + POKER + PRIVATE CLUB（横向品牌，节点 190x38）
    c = Image.new("RGBA", (600, 96), (0, 0, 0, 0))
    tile = make_dark_tile(84)
    tile = paste_emblem(tile, master, width_ratio=0.76)
    c.alpha_composite(tile, (4, 6))
    mask = poker_alpha(master, 212)  # 高约 49
    layer = Image.new("RGBA", mask.size, (255, 255, 255, 0))
    layer.putalpha(mask)
    c.alpha_composite(layer, (104, 12))
    d = ImageDraw.Draw(c)
    f = ImageFont.truetype(FONT_REG, 19)
    draw_tracked_text(d, (107, 66), "PRIVATE CLUB", f, (196, 198, 204, 235), tracking=3)
    return c


def save(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, "PNG", optimize=True)
    print("wrote", path, img.size)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else ROOT
    m = load_master()
    save(build_login_logo(m), os.path.join(out, "assets/V10/01-登录界面/login_logo.png"))
    save(build_register_brand(m), os.path.join(out, "assets/V10/01-登录界面/register_brand.png"))
    save(build_lobby_brand(m), os.path.join(out, "assets/V10/02-大厅/lobby_brand.png"))
    save(build_nav_center(m), os.path.join(out, "assets/V10/02-大厅/lobby_nav_center.png"))
    save(build_st_logo(m), os.path.join(out, "assets/V10/07-弹窗/settings/st_logo.png"))
    # Web 加载层内联图标 208x208 webp
    icon = make_icon(208)
    buf = io.BytesIO()
    icon.save(buf, "WEBP", quality=92, method=6)
    if len(sys.argv) > 2 and sys.argv[2] == "--webp-out":
        open(os.path.join(out, "webloading_icon.webp"), "wb").write(buf.getvalue())
        print("wrote webloading_icon.webp", len(buf.getvalue()))


if __name__ == "__main__":
    main()
