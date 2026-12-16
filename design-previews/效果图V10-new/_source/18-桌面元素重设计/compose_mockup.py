#!/usr/bin/env python3
"""把 18-桌面元素重设计 的三张新素材合成到用户实机截图（去旧元素/去绿圈）上，输出 750×1624 实机效果图。"""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np, cv2, os

SRC = '/Users/yy/Library/Application Support/Doubao/ClipboardTemp/e684f78b-ef2c-4d54-81a4-9620177b40c5.png'
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, '..', '..', '18-桌面元素重设计'))
os.makedirs(OUT, exist_ok=True)

CROP = (53, 9, 803, 1633)   # 750 x 1624
im = Image.open(SRC).convert('RGB').crop(CROP)
W, H = im.size
arr = np.array(im)

# ---------- 1) 构建去除遮罩 ----------
mask = np.zeros((H, W), np.uint8)

def rect_abs(x0, y0, x1, y1):
    x0 = max(0, x0 - CROP[0]); x1 = min(W, x1 - CROP[0])
    y0 = max(0, y0 - CROP[1]); y1 = min(H, y1 - CROP[1])
    mask[y0:y1, x0:x1] = 255

def ellipse_abs(cx, cy, rx, ry):
    cx -= CROP[0]; cy -= CROP[1]
    cv2.ellipse(mask, (int(round(cx)), int(round(cy))), (int(rx), int(ry)), 0, 0, 360, 255, -1)

# 绿圈
r, g, b = arr[:, :, 0].astype(int), arr[:, :, 1].astype(int), arr[:, :, 2].astype(int)
green = ((g > 45) & (g > b + 28) & (g > r * 0.98 + 4) & (r < 190)).astype(np.uint8) * 255
green = cv2.dilate(green, np.ones((5, 5), np.uint8), iterations=1)
mask = np.maximum(mask, green)

# 旧资源条两行胶囊（含边缘阴影）
rect_abs(305, 507, 552, 570)
rect_abs(305, 565, 552, 628)
# 旧地九王 Logo
rect_abs(324, 717, 536, 792)
# 被绿线压住的房号文字行（随后按原样重绘）
rect_abs(330, 787, 548, 828)
# 旧 BF 筹码（下注位 3 个 + 名字条 3 个）
chips = [
    (609, 351, 21), (244, 693, 21), (609, 1024, 21),
    (660, 454, 22), (81, 795, 22), (659, 1125, 21),
]
for cx, cy, rr in chips:
    ellipse_abs(cx, cy, rr, rr)

# inpaint（TELEA 适合平滑渐变桌面）
bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
inp = cv2.inpaint(bgr, mask, 4, cv2.INPAINT_TELEA)
inp = cv2.cvtColor(inp, cv2.COLOR_BGR2RGB).astype(np.float32)

# 给 inpaint 区域补一点桌面原有的细噪点，避免死平滑
rng = np.random.default_rng(20261216)
noise = rng.normal(0, 2.2, (H, W, 1)).astype(np.float32)
m3 = (mask > 0).astype(np.float32)[:, :, None]
# 只对非绿圈(即元素区)加噪，绿圈区域也在 mask 里，同样加一点可接受
inp = np.clip(inp + noise * m3, 0, 255).astype(np.uint8)
base = Image.fromarray(inp, 'RGB').convert('RGBA')
base.save('/tmp/mockup_base_clean.png')

# ---------- 2) 合成新元素 ----------
def paste_center(dst, src, cx, cy, visible_d=35.0, asset_coin_d=228.6, cy_ratio=None):
    """按可见圆直径缩放并贴到 (cx, cy) 绝对坐标（截图坐标）。"""
    s = visible_d / asset_coin_d
    nw = max(1, int(round(src.width * s)))
    nh = max(1, int(round(src.height * s)))
    im2 = src.resize((nw, nh), Image.LANCZOS)
    px = int(round(cx - CROP[0] - nw * 0.5))
    py = int(round(cy - CROP[1] - nh * 0.5))
    dst.alpha_composite(im2, (px, py))

capsule = Image.open(os.path.join(HERE, 'capsule_bg.png')).convert('RGBA').resize((230, 70), Image.LANCZOS)
chip = Image.open(os.path.join(HERE, 'bf_chip.png')).convert('RGBA')
logo = Image.open(os.path.join(HERE, 'dijiuhwang_logo.png')).convert('RGBA').resize((200, 67), Image.LANCZOS)

art_circle = Image.open(os.path.join(HERE, 'label_circle.png')).convert('RGBA')
art_pi = Image.open(os.path.join(HERE, 'label_pi.png')).convert('RGBA')

# 2x 标签层：在 4 倍画布绘制文字再缩小，边缘更干净
def draw_label_text(text, font_px_disp, fill=(255, 247, 234, 255), stroke=(22, 7, 10, 230), stroke_w=1.1, anchor='mm'):
    """返回 4x 绘制后缩到 1x 的文字小图，以及粘贴锚点(相对图左上)。"""
    scale = 4
    fsize = int(round(font_px_disp * scale))
    font = ImageFont.truetype('/Volumes/SSD/qing/assets/font/PingFF.ttf', fsize)
    sw = max(1, int(round(stroke_w * scale)))
    tw, th = fsize * (len(text) + 4), fsize * 2
    tmp = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    d.text((tw / 2, fsize), text, font=font, fill=fill, anchor=anchor,
           stroke_width=sw, stroke_fill=stroke)
    bb = tmp.getbbox()
    tmp = tmp.crop(bb)
    return tmp.resize((max(1, tmp.width // scale), max(1, tmp.height // scale)), Image.LANCZOS)

# 胶囊节点左上角（截图像素 - crop 偏移）
cap_x = 258; cap_y1 = 495; cap_y2 = 552
for cy0 in (cap_y1, cap_y2):
    base.alpha_composite(capsule, (cap_x, cy0))

# 左侧字标（按截图既有比例约 68×36 显示，左内边距 ~8）
def put_art(art, cap_x, cap_y, dx=15, dy=19, w=58, h=31):
    a = art.resize((w, h), Image.LANCZOS)
    base.alpha_composite(a, (cap_x + dx, cap_y + dy))

put_art(art_circle, cap_x, cap_y1)
put_art(art_pi, cap_x, cap_y2)

# 文字：x1 / 9 / 3
# 位置按 prefab: 几芒左对齐 x=172(2x)->86 disp, 数值中心 x=317(2x)->158.5 disp
for cap_y, txt_x1, num in ((cap_y1, 'x1', '9'), (cap_y2, None, '3')):
    if txt_x1:
        t = draw_label_text(txt_x1, 22, stroke_w=1.1)
        base.alpha_composite(t, (cap_x + 88, cap_y + 35 - t.height // 2 - 1))
    t2 = draw_label_text(num, 24, stroke_w=1.2)
    base.alpha_composite(t2, (cap_x + 158 - t2.width // 2, cap_y + 35 - t2.height // 2 - 1))

# 新 Logo：图像内容中心对齐旧 logo 中心 (429, 754) abs -> crop (376, 745)
logo_w, logo_h = 200, 67
lx = int(round((429 - CROP[0]) - logo_w / 2))
ly = int(round((754 - CROP[1]) - 52.5 / 100 * logo_h))
base.alpha_composite(logo, (lx, ly))

# 新筹码：按旧筹码的可见直径贴回 6 个位置
chip_specs = [
    (609, 351, 35), (244, 693, 35), (609, 1024, 35),
    (660, 454, 35), (81, 795, 35), (659, 1125, 34),
]
for cx, cy, d in chip_specs:
    paste_center(base, chip, cx, cy, visible_d=d)

# 重绘被绿线压住的「房号:406405」文字行（原位置、原尺寸、白色）
fh = draw_label_text('房号:406405', 28.5, fill=(250, 246, 246, 255), stroke=(0, 0, 0, 0), stroke_w=0)
fh_x = int(round(435 - CROP[0] - fh.width / 2))
fh_y = int(round(807 - CROP[1] - fh.height / 2))
base.alpha_composite(fh, (fh_x, fh_y))

out = base.convert('RGB')
save_path = os.path.join(OUT, '01-桌面元素-实机效果.png')
out.save(save_path)
print('saved', save_path, out.size)
# 局部放大用于检查
out.crop((250, 480, 560, 800)).resize((930, 960), Image.LANCZOS).save('/tmp/mockup_zoom_center.png')
out.crop((560, 320, 720, 480)).resize((640, 640), Image.LANCZOS).save('/tmp/mockup_zoom_chip.png')