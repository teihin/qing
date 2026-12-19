"""V10 一键邀请 Spine 贴图换皮（只换 yaoqing.png，不动 atlas/json/动画）。

atlas 450×265 分区（保持原像素尺寸与旋转设置）：
  q    : xy(2,2)   277×261  原图 298×278 offset(11,8)  —— 暖金旋转光环（保留原光环形状，仅换色）
  di   : xy(281,96) 167×167 原图 171×171 offset(2,2)  —— 圆形酒红玻璃按钮底
  font : xy(281,3)  96×91  旋转存储（orig 93×98 offset(1,1)）—— 金色两行「一键/邀请」
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
import math, shutil, sys

ROOT = Path("/Volumes/SSD/qing")
ATLAS_PNG = ROOT / "assets/动画/邀请/yaoqing.png"
OUT = ROOT / "design-previews/效果图V10-new/31-一键邀请"
SRC_SHOT = Path("/Users/yy/Library/Application Support/Doubao/ClipboardTemp/f924780c-821f-4dc4-8164-ab0fbc58c374.png")
FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"

# 原 atlas 区域（像素）
Q_BOX = (2, 2, 2 + 277, 2 + 261)
DI_BOX = (281, 96, 281 + 167, 96 + 167)
FONT_BOX = (281, 3, 281 + 96, 3 + 91)


def smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def mix(c1, c2, t):
    c1 = np.asarray(c1, np.float32)
    c2 = np.asarray(c2, np.float32)
    t = np.asarray(t, np.float32)
    if t.ndim == 2:
        t = t[..., None]
    return c1 * (1 - t) + c2 * t


def recolored_q():
    """保留原 q 光环的 alpha/形状/亮度分布（动画观感不变），只把冷白蓝改成香槟暖金。"""
    old = Image.open("/tmp/yaoqing_old.png").convert("RGBA").crop(Q_BOX)
    a = np.asarray(old).astype(np.float32)
    alpha = a[:, :, 3:4] / 255.0
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt((xx - (w - 1) / 2.0) ** 2 + (yy - (h - 1) / 2.0) ** 2)
    # 环芯更亮偏香槟白，外圈偏暖金
    t = np.clip((r - 88.0) / 34.0, 0, 1)
    core = np.array([255, 238, 202], np.float32)
    outer = np.array([248, 206, 138], np.float32)
    col = core[None, None, :] * (1 - t[..., None]) + outer[None, None, :] * t[..., None]
    # 保留原 texture 的明暗细节（低频照度），避免完全平涂
    lum = a[:, :, :3].mean(axis=2, keepdims=True)
    detail = np.clip(0.86 + 0.14 * (lum / 255.0), 0.72, 1.05)
    col = np.clip(col * detail, 0, 255)
    out = np.dstack([col, a[:, :, 3:4]]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def render_di(size=167, ss=6):
    W = size * ss
    xs = (np.arange(W, dtype=np.float32) + 0.5) / ss - 0.5
    X, Y = np.meshgrid(xs, xs)
    c = (size - 1) / 2.0  # 83.0
    dx, dy = X - c, Y - c
    r = np.sqrt(dx * dx + dy * dy)
    th = np.arctan2(dy, dx)
    th_deg = np.degrees(th)

    # ---------- 玻璃体颜色（r < 67.6） ----------
    nx, ny = dx / 68.0, dy / 68.0
    diag = np.clip(-0.55 * nx - 0.80 * ny, -1, 1)  # 左上亮、右下暗
    l = 0.5 + 0.5 * diag
    body = mix((23, 11, 14), (66, 23, 31), l)
    # 边缘轻微压暗
    body *= (1.0 - 0.16 * smoothstep(r / 68.0, 0.78, 1.0))[..., None]

    # 左上奶油粉玻璃反光（与 HUD 圆形按钮一致）
    d_ang = np.arctan2(np.sin(th - math.radians(-137)), np.cos(th - math.radians(-137)))
    gloss = np.exp(-((r - 58.0) / 10.5) ** 2) * np.exp(-(d_ang / 0.58) ** 2)
    body = body + np.array([104, 76, 72], np.float32)[None, None, :] * gloss[..., None]
    # 更柔和的整体左上光泽
    gloss2 = np.exp(-((r - 38.0) / 24.0) ** 2) * np.exp(-(d_ang / 0.85) ** 2)
    body = body + np.array([46, 24, 24], np.float32)[None, None, :] * gloss2[..., None]

    # 底部内圈暗红反光弧
    d_bot = np.arctan2(np.sin(th - math.radians(90)), np.cos(th - math.radians(90)))
    red_arc = np.exp(-((r - 63.2) / 1.55) ** 2) * np.exp(-(d_bot / 0.78) ** 2)
    body = body + np.array([152, 48, 52], np.float32)[None, None, :] * red_arc[..., None]
    red_soft = np.exp(-((r - 56.0) / 13.0) ** 2) * np.exp(-(d_bot / 0.95) ** 2)
    body = body + np.array([38, 10, 14], np.float32)[None, None, :] * red_soft[..., None]
    body = np.clip(body, 0, 255)

    # ---------- 径向金属圈层（与外圈 HUD 圆按钮同比例） ----------
    t_ang = 0.5 + 0.5 * np.cos(th - math.radians(-135))  # 左上最亮
    # 金属高光竖带（左上偏上）
    d_hi = np.arctan2(np.sin(th - math.radians(-115)), np.cos(th - math.radians(-115)))
    streak = np.exp(-(d_hi / 0.22) ** 2)[..., None] * 0.45

    col = body.copy()
    # 玻璃体边缘到内倒角的过渡
    m = r > 67.6
    col[m] = np.array([64, 23, 28], np.float32)
    # 玫瑰铜内倒角亮线（r≈68.5），向内快速落到深色
    bevel = np.exp(-((r - 68.45) / 0.55) ** 2)
    bevel_col = mix((84, 34, 36), (196, 122, 102), t_ang)
    sel_bevel = m & (r <= 70.2)
    b_t = np.clip((r - 67.6) / (68.45 - 67.6), 0, 1)  # 0 内 -> 1 亮线
    b_t2 = np.clip((r - 68.45) / (70.2 - 68.45), 0, 1)  # 亮线 -> 深色
    inner_c = np.array([72, 26, 31], np.float32)
    line_c = mix((86, 34, 38), (188, 114, 96), t_ang)
    dark_c = np.array([22, 13, 13], np.float32)
    bevel_col = inner_c[None, None, :] * (1 - b_t[..., None]) + line_c * b_t[..., None]
    bevel_col = bevel_col * (1 - b_t2[..., None]) + dark_c[None, None, :] * b_t2[..., None]
    col[sel_bevel] = bevel_col[sel_bevel]

    # 深色间隙 70.2..74.4
    sel = r > 70.2
    col[sel] = np.array([22, 13, 13], np.float32)

    # 内金圈 74.4..77.4
    inner_gold = mix((150, 99, 49), (238, 195, 132), t_ang) + 22 * streak
    sel = r > 74.4
    col[sel] = inner_gold[sel]

    # 暗槽 77.4..78.1
    groove_c = mix((112, 70, 36), (172, 118, 64), t_ang)
    sel = r > 77.4
    col[sel] = groove_c[sel]

    # 外金圈 78.1..82.0
    outer_gold = mix((180, 124, 62), (252, 229, 182), t_ang) + 26 * streak
    sel = r > 78.1
    col[sel] = outer_gold[sel]

    # 最外圈高光边 82.0..82.6
    edge_c = mix((206, 176, 128), (250, 240, 214), t_ang)
    sel = r > 82.0
    col[sel] = edge_c[sel]

    # alpha：外径 82.6，像素级抗锯齿
    alpha = np.clip((82.6 - r) / 0.95 + 0.5, 0, 1)
    col = np.clip(col, 0, 255)
    rgba = np.dstack([col, alpha[..., None] * 255.0])
    img = Image.fromarray(rgba.astype(np.uint8), "RGBA")
    return img.resize((size, size), Image.LANCZOS)


def render_font_region(ss=8):
    """返回未旋转的 91×96 金色两行「一键 / 邀请」。"""
    w, h = 91, 96
    W, H = w * ss, h * ss
    size = 44
    f = ImageFont.truetype(FONT, size * ss, index=1)
    lines = ["一键", "邀请"]

    # 两个文本行分别量取墨迹 bbox
    tmp = ImageDraw.Draw(Image.new("L", (4, 4)))
    boxes = [tmp.textbbox((0, 0), ln, font=f) for ln in lines]
    heights = [b[3] - b[1] for b in boxes]
    widths = [b[2] - b[0] for b in boxes]
    gap = 5 * ss
    total_h = sum(heights) + gap
    top = (H - total_h) / 2.0

    fill_mask = Image.new("L", (W, H), 0)
    stroke_mask = Image.new("L", (W, H), 0)
    y = top
    for ln, b, lw, lh in zip(lines, boxes, widths, heights):
        x = (W - lw) / 2.0 - b[0]
        yy = y - b[1]
        ImageDraw.Draw(fill_mask).text((x, yy), ln, font=f, fill=255)
        ImageDraw.Draw(stroke_mask).text((x, yy), ln, font=f, fill=255,
                                          stroke_width=int(round(1.35 * ss)), stroke_fill=255)
        y += lh + gap
    # 金色纵向渐变（高光→暖金）
    arr = np.zeros((H, W, 3), np.float32)
    ys = np.linspace(0, 1, H, dtype=np.float32)
    stops = [(0.0, (255, 248, 226)), (0.30, (253, 232, 188)), (0.62, (244, 202, 136)), (1.0, (212, 152, 82))]
    for c in range(3):
        val = np.interp(ys, [s[0] for s in stops], [s[1][c] for s in stops])
        arr[:, :, c] = val[:, None]
    # 轻微竖向金属亮带
    gloss = np.exp(-((ys - 0.20) / 0.10) ** 2) * 12.0
    arr = np.clip(arr + gloss[:, None, None], 0, 255)

    fm = np.asarray(fill_mask).astype(np.float32) / 255.0
    sm = np.asarray(stroke_mask).astype(np.float32) / 255.0
    # 描边/外轮廓：深酒红
    out = np.zeros((H, W, 4), np.float32)
    out[..., :3] = (42, 11, 14)
    out[..., 3] = sm * 255.0
    # 柔和投影
    shadow = Image.fromarray((sm * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.1 * ss))
    sh = np.asarray(shadow).astype(np.float32) / 255.0
    sh_layer = np.zeros((H, W, 4), np.float32)
    sh_layer[..., :3] = (22, 4, 6)
    sh_layer[..., 3] = sh * 190.0
    # 填充层（带描边外沿的抗锯齿由 stroke mask 外扩 1px 保证）
    fill_rgba = np.dstack([arr, fm * 255.0])

    def to_img(a4):
        return Image.fromarray(np.clip(a4, 0, 255).astype(np.uint8), "RGBA")

    img = to_img(sh_layer)
    img.alpha_composite(to_img(out))
    img.alpha_composite(to_img(fill_rgba))
    return img.resize((w, h), Image.LANCZOS)


def build_atlas():
    OUT.mkdir(parents=True, exist_ok=True)
    # 备份旧图到 /tmp（脚本重复运行也保留最初版本）
    if not Path("/tmp/yaoqing_old.png").exists():
        shutil.copy(ATLAS_PNG, "/tmp/yaoqing_old.png")
    old = Image.open("/tmp/yaoqing_old.png").convert("RGBA")
    atlas = old.copy()

    q_new = recolored_q()
    atlas.paste(q_new, (Q_BOX[0], Q_BOX[1]))

    di_new = render_di(167, ss=6)
    atlas.paste(di_new, (DI_BOX[0], DI_BOX[1]))

    font_upright = render_font_region(ss=8)  # 91×96
    # orig 93×98 带 1px 透明边；再裁 91×96 旋转 +90° 存回 atlas（96×91）
    font_packed = font_upright.rotate(90, expand=True)
    assert font_packed.size == (96, 91), font_packed.size
    atlas.paste(font_packed, (FONT_BOX[0], FONT_BOX[1]))

    atlas.save(ATLAS_PNG, "PNG", optimize=True)
    return atlas, q_new, di_new, font_upright


def composite_layers(bg, di, q, font, cx, cy, scale):
    """近似 Spine additive 渲染（q / di2 用 add；di 正常混合）。"""
    import cv2
    base = np.asarray(bg.convert("RGB")).astype(np.float32).copy()

    def place_add(tex, alpha_mul=1.0, overlay_di=False):
        nw, nh = int(round(tex.width * scale)), int(round(tex.height * scale))
        timg = tex.resize((nw, nh), Image.LANCZOS)
        arr = np.asarray(timg).astype(np.float32)
        x0 = int(round(cx - nw / 2)); y0 = int(round(cy - nh / 2))
        x1, y1 = x0 + nw, y0 + nh
        sx0, sy0 = max(0, -x0), max(0, -y0)
        dx0, dy0 = max(0, x0), max(0, y0)
        dx1, dy1 = min(base.shape[1], x1), min(base.shape[0], y1)
        sub = arr[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)]
        a = sub[:, :, 3:4] / 255.0 * alpha_mul
        base[dy0:dy1, dx0:dx1] = np.clip(base[dy0:dy1, dx0:dx1] + sub[:, :, :3] * a, 0, 255)

    def place_normal(tex, alpha_mul=1.0):
        nw, nh = int(round(tex.width * scale)), int(round(tex.height * scale))
        timg = tex.resize((nw, nh), Image.LANCZOS)
        arr = np.asarray(timg).astype(np.float32)
        x0 = int(round(cx - nw / 2)); y0 = int(round(cy - nh / 2))
        x1, y1 = x0 + nw, y0 + nh
        sx0, sy0 = max(0, -x0), max(0, -y0)
        dx0, dy0 = max(0, x0), max(0, y0)
        dx1, dy1 = min(base.shape[1], x1), min(base.shape[0], y1)
        sub = arr[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)]
        a = sub[:, :, 3:4] / 255.0 * alpha_mul
        base[dy0:dy1, dx0:dx1] = base[dy0:dy1, dx0:dx1] * (1 - a) + sub[:, :, :3] * a

    # q additive（中心对齐；q 裁剪区域有 11/9 的偏移，需还原逻辑 298×278 中心）
    q_padded = Image.new("RGBA", (298, 278), (0, 0, 0, 0))
    q_padded.paste(q, (11, 9))
    place_add(q_padded, alpha_mul=0.86)
    place_normal(di, 1.0)
    # di2 additive 脉冲峰值（0x53/255≈0.325）
    place_add(di, alpha_mul=0.10)
    # font（91×96 居中；原 offset 与 y -3.5 很微小，预览按居中处理）
    place_normal(font, 1.0)
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")


def make_previews(atlas, q_new, di_new, font_upright):
    OUT.mkdir(parents=True, exist_ok=True)
    # 1) 细节展示图：酒红牌桌底 + 按钮大图
    W, H = 900, 720
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W * 0.5) / (W * 0.75)) ** 2 + ((yy - H * 0.5) / (H * 0.8)) ** 2)
    base = np.zeros((H, W, 3), np.float32)
    fall = np.clip(1 - 0.55 * d, 0.45, 1)
    base[:, :, 0] = 92 * fall + 6
    base[:, :, 1] = 16 * fall + 3
    base[:, :, 2] = 24 * fall + 4
    bg = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")
    detail = composite_layers(bg, di_new, q_new, font_upright, W / 2, H / 2, scale=2.55)
    detail.save(OUT / "01-一键邀请-按钮细节.png")

    # 2) 实机截图合成预览
    import cv2
    shot = Image.open(SRC_SHOT).convert("RGB")
    arr = np.asarray(shot).copy()
    hh, ww = arr.shape[:2]
    # 原按钮蓝盘中心/直径实测：bbox (338,1116)-(461,1239) → 中心 (399.5,1177.5)，直径 124
    cx, cy = 399.5, 1177.5
    yy2, xx2 = np.mgrid[0:hh, 0:ww]
    mask = (((xx2 - cx) ** 2 + (yy2 - cy) ** 2) <= 101 ** 2).astype(np.uint8) * 255
    cleaned = cv2.inpaint(arr, mask, 9, cv2.INPAINT_TELEA)
    # 轻微补回牌桌噪点，避免大块糊斑
    rng = np.random.default_rng(11)
    grain = cv2.GaussianBlur(rng.normal(0, 2.0, (hh, ww)).astype(np.float32), (0, 0), 1.0)
    sel = mask > 0
    for c in range(3):
        ch = cleaned[:, :, c].astype(np.float32)
        ch[sel] += grain[sel]
        cleaned[:, :, c] = np.clip(ch, 0, 255).astype(np.uint8)
    bg_shot = Image.fromarray(cleaned, "RGB")
    # 游戏内显示缩放：167px 贴图渲染为 123px 直径（原蓝盘 124）
    scale = 123.0 / 167.0
    mock = composite_layers(bg_shot, di_new, q_new, font_upright, cx, cy, scale)
    mock.save(OUT / "02-一键邀请-实机合成预览.png")
    # 局部放大
    mock.crop((250, 1030, 550, 1330)).resize((600, 600), Image.LANCZOS).save(OUT / "03-一键邀请-实机局部放大.png")
    return detail


if __name__ == "__main__":
    atlas, q_new, di_new, font_upright = build_atlas()
    make_previews(atlas, q_new, di_new, font_upright)
    print("atlas saved:", ATLAS_PNG, atlas.size)
    print("previews:", OUT)